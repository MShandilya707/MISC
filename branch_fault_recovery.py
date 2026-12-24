#!/usr/bin/env python3
"""Opportunity screen: inject a fault, then branch from one saved state.

For each case: run the frozen policy with one fault (--fault drop forces the
gripper open; --fault nudge shifts the target object as the gripper starts to
close), save the state at the first replanning boundary after the fault, then run
continue / hold / retreat / home from that same state with aligned policy seeds.
Continue is run twice; a case that does not repeat is marked invalid and left
out of the summary, because rescue and harm cannot be read from it.

For data collection, pass --output DIR --resume: the same command continues where
it stopped. Each case saves the trunk's proprioception, actions and the images and
action chunks at every policy query.

The decision time uses the known fault schedule (privileged), so this measures
whether responses differ in value. It is not a monitor. Requires
serve_seeded_policy.py on the same machine. Simulation only.
"""

import argparse
import collections
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import sys

import checkpoint_portability_audit as portability
import compare_checkpoint_hold as controller_hold
import recovery_pilot as shared


ARMS = ("continue", "hold", "retreat", "home", "reseed", "replan")
# These arms ask the policy with different random seeds from "continue".
RESEEDED = ("reseed", "replan")
CHUNK = 5            # actions executed per policy query
# Multiples of CHUNK keep query times aligned across arms.
MACRO_STEPS = {"hold": 10, "retreat": 10, "home": 40, "replan": 10}
DEADLINE = 220
ACTION_ATOL = 1e-7
PROPRIO_KEYS = ("robot0_eef_pos", "robot0_eef_quat", "robot0_gripper_qpos")
# Settings that may differ between a run and its resumption.
RESUMABLE_SETTINGS = ("tasks", "inits", "output", "resume", "port", "no_videos")


class Dropout:
    """Force the gripper open for a window that starts after the first close command."""

    def __init__(self, delay, duration):
        if delay < 0 or duration < 0:
            raise ValueError("delay and duration must be non-negative")
        self.delay, self.duration = delay, duration
        self.close_step = None

    def apply(self, requested, step, np):
        applied = np.array(requested, dtype=float)
        if self.close_step is None and applied[-1] > 0.5:
            self.close_step = step
        active = (self.close_step is not None and
                  0 <= step - self.close_step - self.delay < self.duration)
        if active:
            applied[-1] = -1.0
        return applied, active

    def disturb(self, requested, step):
        pass

    def finished(self, step):
        return self.close_step is not None and step >= self.close_step + self.delay + self.duration


class MissedGrasp:
    """Move the target object once, just as the policy first commands a close."""

    def __init__(self, move, wait):
        self.move, self.wait = move, wait
        self.close_step = None

    def disturb(self, requested, step):
        if self.close_step is None and requested[-1] > 0.5:
            self.close_step = step
            self.move()

    def apply(self, requested, step, np):
        return np.array(requested, dtype=float), False

    def finished(self, step):
        return self.close_step is not None and step >= self.close_step + self.wait


def nudge_offset(task, init, distance, np):
    """A fixed, reproducible horizontal direction for each case."""
    angle = 2 * np.pi * policy_seed(task, init, -1) / 2**32
    return distance * np.array([np.cos(angle), np.sin(angle)])


class ImageCache:
    """Reuse the first rendered policy images for a bit-identical simulator state.

    On the A100, EGL rendering of one frozen state sometimes differs by one grey
    level in one value, which is enough to change the policy's actions.
    """

    KEYS = ("observation/image", "observation/wrist_image")

    def __init__(self):
        self.images, self.reused = {}, 0

    def apply(self, state, inputs):
        key = state.tobytes()
        if key in self.images:
            self.reused += 1
            inputs.update(self.images[key])
        else:
            self.images[key] = {name: inputs[name].copy() for name in self.KEYS}
        return inputs


def policy_seed(task, init, step, salt=""):
    key = "misc-branch-v1:{}:{}:{}{}".format(task, init, step, salt)
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "little")


def policy_salt(arm):
    """Extra text that changes the policy's random seed for the reseeded arms."""
    return ":new-seed" if arm in RESEEDED else ""


def macro_action(arm, last_gripper, retreat_z, np):
    action = np.zeros(7)
    if arm == "hold":
        action[-1] = last_gripper
    elif arm == "retreat":
        action[2] = retreat_z
        action[-1] = -1.0
    elif arm == "replan":
        action[-1] = -1.0          # open the gripper without moving
    else:
        raise ValueError(arm)
    return action


def home_action(observation, home, convention, Rotation, np):
    """One open-gripper step toward the episode's starting pose (proprioception only)."""
    position = (np.asarray(home[0]) - observation["robot0_eef_pos"]) / 0.05
    target = Rotation.from_quat(home[1])
    current = Rotation.from_quat(observation["robot0_eef_quat"])
    relative = target * current.inv() if convention == "left" else current.inv() * target
    return np.concatenate((controller_hold.limit_norm(position, 1.0, np),
                           controller_hold.limit_norm(relative.as_rotvec() / 0.5, 1.0, np), [-1.0]))


def run_segment(env, observation, start, query, np, fault=None, arm="continue",
                last_gripper=-1.0, retreat_z=0.2, stop_at_decision=False,
                homing=None, deadline=DEADLINE, history=None):
    """Step from `start` until success, the deadline, or the decision boundary.

    `query(step, observation)` returns an action chunk and its input digest.
    Returns (row, actions, states, frames, observation).
    """
    queue = collections.deque()
    actions, frames, digests = [], [], []
    states = [np.array(env.get_sim_state(), copy=True)]
    success = bool(env.check_success())
    stop = "success" if success else "deadline"
    step, requested_gripper = start, last_gripper
    while step < deadline and not success:
        if stop_at_decision and not queue and step % CHUNK == 0 and fault.finished(step):
            stop = "decision_point"
            break
        frames.append(np.ascontiguousarray(observation["agentview_image"][::-1, ::-1]))
        if step - start < MACRO_STEPS.get(arm, 0):
            action = (homing(observation) if arm == "home"
                      else macro_action(arm, last_gripper, retreat_z, np))
        else:
            if not queue:
                chunk, digest = query(step, observation)
                digests.append(digest)
                queue.extend(np.array(chunk[:CHUNK], copy=True))
            action = queue.popleft()
        requested_gripper = float(action[-1])
        if history is not None:
            record = {key: np.array(observation[key], copy=True) for key in PROPRIO_KEYS}
            record["requested_action"] = np.array(action, copy=True)
            history.append(record)
        if fault is not None:
            fault.disturb(action, step)
            action, _ = fault.apply(action, step, np)
        observation, _, done, _ = env.step(action.tolist())
        step += 1
        actions.append(np.array(action, copy=True))
        states.append(np.array(env.get_sim_state(), copy=True))
        if not np.isfinite(states[-1]).all():
            raise RuntimeError("Nonfinite simulator state")
        success = bool(env.check_success())
        if success:
            stop = "success"
        elif done:
            stop = "environment_done"
            break
    row = {"arm": arm, "success": success, "end_step": step, "stop_reason": stop,
           "input_sha256": digests, "last_requested_gripper": requested_gripper}
    return row, np.array(actions).reshape((-1, 7)), np.stack(states), frames, observation


def first_difference(left, right, atol, np):
    """Index of the first differing row within the shared length, else None."""
    for index in range(min(len(left), len(right))):
        if np.max(np.abs(left[index] - right[index])) > atol:
            return index
    return None


def repeat_check(first, second, np, atol):
    """Compare two (row, actions, states, ...) results from the same saved state."""
    la, ls, ra, rs = first[1], first[2], second[1], second[2]
    same = la.shape == ra.shape and ls.shape == rs.shape
    action_error = float(np.max(np.abs(la - ra))) if same and la.size else None
    state_error = float(np.max(np.abs(ls - rs))) if same else None
    matched = bool(same and first[0]["input_sha256"] == second[0]["input_sha256"]
                   and first[0]["success"] == second[0]["success"]
                   and (action_error is None or action_error <= ACTION_ATOL)
                   and state_error <= atol)
    # Where they part, counted from the decision point. Queries happen every
    # CHUNK steps, so query k is made at step k * CHUNK.
    queries = [a == b for a, b in zip(first[0]["input_sha256"], second[0]["input_sha256"])]
    return {"matched": matched, "max_action_error": action_error, "max_state_error": state_error,
            "same_length": same, "lengths": [len(la), len(ra)],
            "first_input_mismatch_query": queries.index(False) if False in queries else None,
            "first_action_mismatch_step": first_difference(la, ra, ACTION_ATOL, np),
            "first_state_mismatch_index": first_difference(ls, rs, atol, np)}


def summarize(cases, key="success"):
    done = [c for c in cases if "branches" in c]
    result = {"eligible_cases": len(done),
              "continue_successes": sum(c["branches"]["continue"][key] for c in done)}
    for arm in ARMS[1:]:
        result[arm] = {
            "successes": sum(c["branches"][arm][key] for c in done),
            "rescued": sum(not c["branches"]["continue"][key] and c["branches"][arm][key] for c in done),
            "harmed": sum(c["branches"]["continue"][key] and not c["branches"][arm][key] for c in done)}
    return result


def case_finished(case):
    return any(key in case for key in ("branches", "ineligible", "invalid"))


def resume_cases(old, settings, script_sha):
    """Finished cases of an earlier run, after checking it is the same experiment."""
    def fixed(values):
        return {k: v for k, v in values.items() if k not in RESUMABLE_SETTINGS}
    if old.get("script_sha256") != script_sha:
        raise RuntimeError("The script changed since this run; use a new --output")
    if fixed(old["settings"]) != fixed(settings):
        raise RuntimeError("Settings differ from this run; use a new --output")
    return [case for case in old["cases"] if case_finished(case)]


def set_aside(path):
    """Keep an interrupted case's files under another name."""
    if path.exists():
        number = 1
        while path.with_name("{}.partial{}".format(path.name, number)).exists():
            number += 1
        path.rename(path.with_name("{}.partial{}".format(path.name, number)))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=Path.home() / "misc/openpi")
    parser.add_argument("--tasks", nargs="+", type=int, default=[0, 4, 7])
    parser.add_argument("--inits", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--fault", choices=("drop", "nudge"), default="drop")
    parser.add_argument("--nudge-distance", type=float, default=0.06,
                        help="Metres the target moves for --fault nudge; 0 is the clean control")
    parser.add_argument("--nudge-wait", type=int, default=20,
                        help="Steps from the nudge to the decision point")
    parser.add_argument("--delay", type=int, default=20,
                        help="Steps from the first close command to the drop (20 steps = 1 s)")
    parser.add_argument("--duration", type=int, default=10, help="Steps the gripper is forced open")
    parser.add_argument("--retreat-z", type=float, default=0.2, help="Normalized +z command, not metres")
    parser.add_argument("--deadline", type=int, default=DEADLINE,
                        help="Step budget shared by every arm; success within 220 is also reported")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--atol", type=float, default=1e-8)
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--resume", action="store_true",
                        help="Continue the run in --output, skipping finished cases")
    parser.add_argument("--no-videos", action="store_true")
    args = parser.parse_args()
    if not 0 < args.retreat_z <= 0.3:
        parser.error("--retreat-z must be in (0, 0.3]")
    if not 0 <= args.nudge_distance <= 0.1:
        parser.error("--nudge-distance must be in [0, 0.1] metres")
    if args.resume and args.output is None:
        parser.error("--resume needs --output")

    os.environ.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / "misc/libero-config"))
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.repo / "third_party/libero"))
    import imageio
    import mujoco
    import numpy as np
    from libero.libero import benchmark
    from scipy.spatial.transform import Rotation
    from openpi_client.websocket_client_policy import WebsocketClientPolicy

    code = Path(__file__).resolve().parent
    audit = portability.load_helper(code / "checkpoint_audit_v2.py")
    ref, evaluator_hash = audit.load_reference(args.repo)
    client = WebsocketClientPolicy(host="127.0.0.1", port=args.port)
    metadata = client.get_server_metadata()
    if metadata.get("misc_seed_protocol") != shared.PROTOCOL:
        raise RuntimeError("Start serve_seeded_policy.py; the ordinary server cannot fix the policy seed")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = (args.output or Path.home() / "misc/runs" / ("fault_branch_" + stamp)).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=args.resume)
    report = {"branch_version": 5, "completed": False,
              "settings": {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()},
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "evaluator_sha256": evaluator_hash, "server_metadata": metadata,
              "limitations": ["injected fault, not natural failure frequency",
                              "decision time uses the known fault schedule",
                              "repeatability checked within one server process only",
                              "policy images are reused for bit-identical simulator states within a case",
                              "development cases; no efficacy or novelty claim"],
              "cases": []}

    def save():
        audit.write_json(output / "report.json", report)

    if args.resume and (output / "report.json").exists():
        old = json.loads((output / "report.json").read_text())
        report["cases"] = resume_cases(old, report["settings"], report["script_sha256"])
        report["earlier_server_metadata"] = old.get("earlier_server_metadata", []) + [old["server_metadata"]]
        print("Resuming: {} cases already finished".format(len(report["cases"])), flush=True)
    finished = {(c["task_id"], c["init_state_id"]) for c in report["cases"]}
    save()
    print("Output: {}".format(output), flush=True)
    suite = benchmark.get_benchmark_dict()["libero_spatial"]()
    spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)

    # Initial states in the outer loop, so a partial run covers every task evenly.
    for init_id in args.inits:
        for task_id in args.tasks:
            if (task_id, init_id) in finished:
                continue
            np.random.seed(args.seed)
            random.seed(args.seed)
            case = {"task_id": task_id, "init_state_id": init_id}
            report["cases"].append(case)
            case_dir = output / "task_{:02d}_init_{:03d}".format(task_id, init_id)
            set_aside(case_dir)
            case_dir.mkdir()
            env, instruction = ref._get_libero_env(suite.get_task(task_id), 256, args.seed)
            cache = ImageCache()
            queries, history = [], []
            try:
                def query(step, observation, salt=""):
                    seed = policy_seed(task_id, init_id, step, salt)
                    inputs = cache.apply(env.get_sim_state(),
                                         shared.request(observation, instruction, seed, ref, np))
                    response = client.infer(inputs)
                    if response.get("misc_policy_seed") != seed:
                        raise RuntimeError("Server did not acknowledge the policy seed")
                    chunk = np.asarray(response["actions"])
                    if chunk.ndim != 2 or chunk.shape[0] < CHUNK or chunk.shape[1] != 7 \
                            or not np.isfinite(chunk).all():
                        raise RuntimeError("Invalid policy action chunk")
                    queries.append((step, inputs["observation/image"].copy(),
                                    inputs["observation/wrist_image"].copy(), chunk.copy()))
                    return chunk, shared.input_digest(inputs, np)

                def video(name, frames):
                    if frames and not args.no_videos:
                        imageio.mimwrite(str(case_dir / (name + ".mp4")), frames, fps=20)

                env.reset()
                env.set_init_state(suite.get_task_init_states(task_id)[init_id])
                for _ in range(10):
                    observation, _, _, _ = env.step(ref.LIBERO_DUMMY_ACTION)
                home = (np.array(observation["robot0_eef_pos"], copy=True),
                        np.array(observation["robot0_eef_quat"], copy=True))
                controller = env.robots[0].controller
                if not controller.use_delta or not np.array_equal(controller.output_max,
                                                                  [.05, .05, .05, .5, .5, .5]):
                    raise RuntimeError("Unexpected controller scaling")
                helper = controller.set_goal.__func__.__globals__["set_goal_orientation"]
                convention = controller_hold.orientation_convention(helper, Rotation, np)

                if args.fault == "drop":
                    fault = Dropout(args.delay, args.duration)
                else:
                    goals = env.env.parsed_problem["goal_state"]
                    if len(goals) != 1 or goals[0][0].lower() != "on":
                        raise RuntimeError("Nudge needs a single 'on' goal to identify the target")
                    target = goals[0][1]
                    joint = env.env.objects_dict[target].joints[0]
                    offset = nudge_offset(task_id, init_id, args.nudge_distance, np)
                    case["nudge"] = {"object": target, "offset_m": offset.tolist()}

                    def move():
                        pose = np.array(env.env.sim.data.get_joint_qpos(joint), copy=True)
                        case["nudge"]["position_before_m"] = pose[:3].tolist()
                        if args.nudge_distance:
                            pose[:2] += offset
                            env.env.sim.data.set_joint_qpos(joint, pose)
                            env.env.sim.forward()

                    fault = MissedGrasp(move, args.nudge_wait)
                trunk = run_segment(env, observation, 0, query, np, fault=fault, stop_at_decision=True,
                                    deadline=args.deadline, history=history)
                saved = {"actions": trunk[1], "states": trunk[2]}
                if history:
                    for key in history[0]:
                        saved[key] = np.stack([record[key] for record in history])
                if queries:
                    for index, key in enumerate(("query_step", "query_image", "query_wrist_image",
                                                 "query_chunk")):
                        saved[key] = np.stack([query_record[index] for query_record in queries])
                np.savez_compressed(str(case_dir / "trunk.npz"), **saved)
                row, observation = trunk[0], trunk[4]
                video("trunk", trunk[3])
                case["trunk"] = dict(row, close_step=fault.close_step)
                if row["stop_reason"] != "decision_point":
                    case["ineligible"] = "trunk ended before the decision point: " + row["stop_reason"]
                    print("task={} init={} ineligible: {}".format(task_id, init_id, case["ineligible"]), flush=True)
                    save()
                    continue

                step, gripper = row["end_step"], row["last_requested_gripper"]
                snapshot = audit.capture(env, spec, mujoco, np)
                digest = shared.observation_digest(observation, np)
                np.savez_compressed(str(case_dir / "decision_point.npz"), step=step,
                                    **{key: np.asarray(observation[key]) for key in shared.OBS_KEYS})

                def branch(arm):
                    restored = shared.restored_observation(env, snapshot, audit, spec, mujoco, np)
                    if shared.observation_digest(restored, np) != digest:
                        raise RuntimeError("Restored observation differs from the decision point")
                    result = run_segment(
                        env, restored, step,
                        lambda at, obs: query(at, obs, policy_salt(arm)), np,
                        arm=arm, last_gripper=gripper,
                        retreat_z=args.retreat_z, deadline=args.deadline,
                        homing=lambda obs: home_action(obs, home, convention, Rotation, np))
                    result[0]["success_by_220"] = result[0]["success"] and result[0]["end_step"] <= DEADLINE
                    return result

                branches = {}
                # Rotate the order so no arm always runs first.
                shift = (task_id + init_id) % len(ARMS)
                for arm in ARMS[shift:] + ARMS[:shift]:
                    result = branch(arm)
                    branches[arm] = result[0]
                    video(arm, result[3])
                    np.savez_compressed(str(case_dir / (arm + ".npz")), actions=result[1], states=result[2])
                    if arm == "continue":
                        first = result
                case["decision_step"] = step
                again = branch("continue")
                np.savez_compressed(str(case_dir / "continue_repeat.npz"), actions=again[1], states=again[2])
                case["repeat_check"] = repeat_check(first, again, np, args.atol)
                if not case["repeat_check"]["matched"]:
                    case["invalid"] = "continue did not repeat"
                    print("task={} init={} repeat=FAILED {}".format(task_id, init_id, case["repeat_check"]),
                          flush=True)
                    save()
                    continue
                case["branches"] = branches
                case["image_sets_reused"] = cache.reused
                print("task={} init={} decision={} {} repeat=OK".format(
                    task_id, init_id, step,
                    " ".join("{}={}".format(a, branches[a]["success"]) for a in ARMS)), flush=True)
                save()
            except Exception as error:
                case["error"] = "{}: {}".format(type(error).__name__, error)
                save()
                raise
            finally:
                env.close()

    report["summary"] = summarize(report["cases"])
    report["summary_by_220"] = summarize(report["cases"], "success_by_220")
    report["invalid_cases"] = sum("invalid" in c for c in report["cases"])
    report["completed"] = True
    save()
    print(json.dumps(report["summary"], indent=2), flush=True)
    print("Report: {}".format(output / "report.json"), flush=True)


if __name__ == "__main__":
    main()

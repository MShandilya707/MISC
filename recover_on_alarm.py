#!/usr/bin/env python3
"""When the live detector raises its alarm, try several responses from that moment.

Each run is made as in collect_detection.py. At the alarm the simulator is saved,
and continue, hold and retry each start from that same state. Rules are in
RECOVERY_TEST.md. Requires serve_seeded_policy.py. Simulation only.
"""

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import sys

import branch_fault_recovery as branch
import collect_detection as det
import live_detect

# (name, how run_segment does it)
RESPONSES = (("continue", "continue"), ("continue_again", "continue"), ("hold", "hold"), ("retry", "home"))
LIMIT, LONG = 330, 480
FREE_SETTINGS = ("tasks", "inits", "faults", "port")


class Alarm(Exception):
    def __init__(self, step, observation):
        super().__init__(step)
        self.step, self.observation = step, observation


def run_to_alarm(env, observation, query, fault, monitor, np):
    """Run the policy until the alarm or the end. Returns (row or None, Alarm or None, history)."""
    history = []

    def watched(step, observation):
        if monitor.check(step, history, observation):
            raise Alarm(step, observation)
        return query(step, observation), str(step)

    try:
        row = branch.run_segment(env, observation, 0, watched, np, fault=fault, deadline=LIMIT,
                                 history=history)[0]
    except Alarm as alarm:
        return None, alarm, history
    return row, None, history


def responses_from(env, alarm, history, fault, query, homing, save_state, restore_state, np,
                   responses=RESPONSES, queries=None, objects=None):
    """Run every response from the state at the alarm.

    `objects()` gives the positions of things the task should leave alone. With it, each
    response records how far they moved from the alarm to step 330 (or its end).
    """
    snapshot = save_state()
    gripper = float(history[-1]["requested_action"][-1])
    out = {}
    for name, arm in responses:
        ask = (queries or {}).get(name, query)
        observation = restore_state(snapshot, alarm.observation)
        before, at_limit, real_step = objects() if objects else {}, {}, env.step
        if objects:
            done_steps = [alarm.step]

            def counted(action):
                result = real_step(action)
                done_steps[0] += 1
                if done_steps[0] == LIMIT:
                    at_limit.update(objects())
                return result

            env.step = counted
        row = branch.run_segment(env, observation, alarm.step, lambda at, obs, ask=ask: (ask(at, obs), str(at)), np,
                                 fault=copy.copy(fault), arm=arm, last_gripper=gripper, homing=homing,
                                 deadline=LONG)[0]
        out[name] = {"success": row["success"] and row["end_step"] <= LIMIT,
                     "success_480": row["success"], "end_step": row["end_step"]}
        if objects:
            env.step = real_step
            after = at_limit or objects()
            out[name]["moved_m"] = {k: round(float(np.linalg.norm(after[k] - before[k])), 4) for k in before}
    return out


def repeats(case):
    a, b = case["responses"]["continue"], case["responses"]["continue_again"]
    return a["success_480"] == b["success_480"] and a["end_step"] == b["end_step"]


def summarise(cases):
    """Per fault: how each response compares with carrying on, on alarmed runs that repeat."""
    out = {}
    for fault in sorted({c["fault"] for c in cases}) + ["all"]:
        mine = [c for c in cases if fault in ("all", c["fault"])]
        alarmed = [c for c in mine if c["alarm_step"] is not None]
        good = [c for c in alarmed if repeats(c)]
        row = {"runs": len(mine), "alarmed": len(alarmed), "did_not_repeat": len(alarmed) - len(good),
               "missed_failures": sum(c["alarm_step"] is None and not c["success"] for c in mine)}
        for key, label in (("success", "330"), ("success_480", "480")):
            base = [c["responses"]["continue"][key] for c in good]
            row["continue_" + label] = sum(base)
            for name in ("hold", "retry"):
                got = [c["responses"][name][key] for c in good]
                row["{}_{}".format(name, label)] = {
                    "successes": sum(got),
                    "rescued": sum(g and not b for g, b in zip(got, base)),
                    "broken": sum(b and not g for g, b in zip(got, base))}
        out[fault] = row
    return out


def read_cases(folder):
    return [json.loads(p.read_text()) for p in sorted(folder.glob("*.json")) if p.name != "settings.json"]


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--faults", nargs="+", choices=det.FAULTS, default=list(det.FAULTS))
    parser.add_argument("--tasks", nargs="+", type=int, default=list(range(10)))
    parser.add_argument("--inits", nargs="+", type=int, default=[28, 29, 30, 31])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--monitor", type=Path, required=True, help="model file from live_detect.py train")
    parser.add_argument("--repo", type=Path, default=Path.home() / "misc/openpi")
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args(argv)
    # The fault settings of the collection the detector was trained on.
    args.nudge_distance, args.goal_distance, args.goal_delay = 0.06, 0.15, 40
    args.drop_delay, args.drop_duration = 20, 80
    if any(i >= 38 for i in args.inits):
        parser.error("starting positions 38 and above are kept for the final test (RECOVERY_TEST.md)")
    return args


def main(argv=None, responses=RESPONSES, make_queries=None, report=None, sources=(), make_objects=None):
    """The optional arguments let another test (reword_on_alarm.py) reuse this run."""
    args = parse_args(argv)
    os.environ.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / "misc/libero-config"))
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.repo / "third_party/libero"))
    import mujoco
    import numpy as np
    from libero.libero import benchmark
    from openpi_client.websocket_client_policy import WebsocketClientPolicy
    from scipy.spatial.transform import Rotation

    code = Path(__file__).resolve().parent
    audit = branch.portability.load_helper(code / "checkpoint_audit_v2.py")
    ref, evaluator_hash = audit.load_reference(args.repo)
    client = WebsocketClientPolicy(host="127.0.0.1", port=args.port)
    if client.get_server_metadata().get("misc_seed_protocol") != branch.shared.PROTOCOL:
        raise RuntimeError("Start serve_seeded_policy.py; the ordinary server cannot fix the policy seed")

    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    model = live_detect.load_model(args.monitor)
    sources = (Path(__file__), Path(branch.__file__), Path(det.__file__), Path(live_detect.__file__),
               args.monitor) + tuple(sources)
    script = hashlib.sha256(b"".join(p.read_bytes() for p in sources)).hexdigest()
    settings = {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()
                if k not in ("output",) + FREE_SETTINGS}
    det.check_settings(output, settings, script)

    suite = benchmark.get_benchmark_dict()["libero_spatial"]()
    spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
    for init in args.inits:
        for task in args.tasks:
            for kind in args.faults:
                name = det.case_name(kind, task, init)
                if (output / (name + ".json")).exists():
                    continue
                np.random.seed(args.seed)
                random.seed(args.seed)
                env, instruction = ref._get_libero_env(suite.get_task(task), 256, args.seed)
                cache = branch.ImageCache()
                try:
                    def query(step, observation, text=None):
                        seed = branch.policy_seed(task, init, step)
                        inputs = cache.apply(env.get_sim_state(),
                                             branch.shared.request(observation, text or instruction, seed, ref, np))
                        response = client.infer(inputs)
                        if response.get("misc_policy_seed") != seed:
                            raise RuntimeError("Server did not acknowledge the policy seed")
                        chunk = np.asarray(response["actions"])
                        if chunk.ndim != 2 or chunk.shape[0] < branch.CHUNK or chunk.shape[1] != 7 \
                                or not np.isfinite(chunk).all():
                            raise RuntimeError("Invalid policy action chunk")
                        return chunk

                    env.reset()
                    env.set_init_state(suite.get_task_init_states(task)[init])
                    for _ in range(10):
                        observation, _, _, _ = env.step(ref.LIBERO_DUMMY_ACTION)
                    home = (np.array(observation["robot0_eef_pos"], copy=True),
                            np.array(observation["robot0_eef_quat"], copy=True))
                    controller = env.robots[0].controller
                    helper = controller.set_goal.__func__.__globals__["set_goal_orientation"]
                    convention = branch.controller_hold.orientation_convention(helper, Rotation, np)

                    def homing(obs):
                        return branch.home_action(obs, home, convention, Rotation, np)

                    def restore_state(snapshot, at_alarm):
                        restored = branch.shared.restored_observation(env, snapshot, audit, spec, mujoco, np)
                        if branch.shared.observation_digest(restored, np) != \
                                branch.shared.observation_digest(at_alarm, np):
                            raise RuntimeError("Restored observation differs from the alarm state")
                        return restored

                    queries, notes = make_queries(env, instruction, query, np) if make_queries else ({}, {})
                    details = {}
                    fault = det.make_fault(kind, env, task, init, args, np, details)
                    monitor = live_detect.Monitor(model, task)
                    row, alarm, history = run_to_alarm(env, observation, query, fault, monitor, np)
                    case = {"fault": kind, "task_id": task, "init_state_id": init,
                            "instruction": instruction, "evaluator_sha256": evaluator_hash}
                    if alarm is None:
                        case.update(alarm_step=None, success=row["success"], end_step=row["end_step"])
                    else:
                        case["alarm_step"] = alarm.step
                        case["responses"] = responses_from(
                            env, alarm, history, fault, query, homing,
                            lambda: audit.capture(env, spec, mujoco, np), restore_state, np,
                            responses=responses, queries=queries,
                            objects=make_objects(env, np) if make_objects else None)
                        case.update(notes)
                    case["finished_utc"] = datetime.now(timezone.utc).isoformat()
                    temporary = output / (name + ".json.partial")
                    temporary.write_text(json.dumps(case, indent=2))
                    os.replace(str(temporary), str(output / (name + ".json")))
                    print("task={} init={} fault={} {}".format(
                        task, init, kind,
                        "no alarm success={}".format(case["success"]) if alarm is None else
                        "ALARM {} ".format(alarm.step) + ("changed={} ".format(case["changed"]) if "changed" in case else "")
                        + " ".join(
                            "{}={}".format(n, r["success"]) for n, r in case["responses"].items())), flush=True)
                finally:
                    env.close()

    for fault, row in (report or summarise)(read_cases(output)).items():
        print("SUMMARY", fault, json.dumps(row), flush=True)


if __name__ == "__main__":
    main()

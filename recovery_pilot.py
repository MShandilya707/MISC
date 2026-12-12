#!/usr/bin/env python3
"""Small paired intervention pilot on this project's own v2 audit checkpoints.

Continue, hold for five steps, or move +z for five steps, then resume pi05.
All branches share the original episode deadline. These are selected correlated
checkpoints, not an unbiased benchmark, trained monitor, or proof of recovery.
Requires the separately supplied serve_seeded_policy.py JAX adapter.
"""

import argparse
import collections
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import pickle
import random
import sys

import checkpoint_portability_audit as portability


PROTOCOL = "misc_seeded_jax_v1"
RESTORE = "integration_forward_reapply_plus_runtime"
OBS_KEYS = ("agentview_image", "robot0_eye_in_hand_image", "robot0_eef_pos",
            "robot0_eef_quat", "robot0_gripper_qpos")
ARMS = ("continue", "hold", "retract")


def policy_seed(task, step, repeat, offset):
    # Global elapsed control time, rather than query count, aligns the random
    # keys after the five-step macro. Different repeats use independent keys.
    key = "misc-pilot-v1:{}:{}:{}:{}".format(task, step, repeat, offset)
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "little")


def observation_digest(observation, np):
    digest = hashlib.sha256()
    for key in OBS_KEYS:
        array = np.ascontiguousarray(observation[key])
        digest.update(key.encode())
        digest.update(str((array.shape, array.dtype.str)).encode())
        digest.update(array.tobytes())
    return digest.hexdigest()


def request(observation, instruction, seed, ref, np):
    # Match the transforms used by our recorded audit and upstream evaluator.
    def camera(key):
        frame = np.ascontiguousarray(observation[key][::-1, ::-1])
        return ref.image_tools.convert_to_uint8(ref.image_tools.resize_with_pad(frame, 224, 224))
    return {"observation/image": camera("agentview_image"),
            "observation/wrist_image": camera("robot0_eye_in_hand_image"),
            "observation/state": np.concatenate((observation["robot0_eef_pos"],
                ref._quat2axisangle(observation["robot0_eef_quat"].copy()),
                observation["robot0_gripper_qpos"])),
            "prompt": instruction, "misc_policy_seed": seed}


def input_digest(inputs, np):
    digest = hashlib.sha256()
    for key in sorted(inputs):
        value = inputs[key]
        digest.update(key.encode())
        if isinstance(value, np.ndarray):
            digest.update(str((value.shape, value.dtype.str)).encode())
            digest.update(np.ascontiguousarray(value).tobytes())
        else:
            digest.update(str(value).encode())
    return digest.hexdigest()


def restored_observation(env, snapshot, audit, spec, mujoco, np):
    audit.restore(env, snapshot, RESTORE, spec, mujoco, np)
    model, data = audit.native_handles(env, mujoco)
    before = audit.integration_state(model, data, spec, mujoco, np)
    # Read the restored observable cache; do not force an extra physics forward.
    observation = env.env._get_observations()
    after = audit.integration_state(model, data, spec, mujoco, np)
    if not np.array_equal(before, after):
        raise RuntimeError("Reading restored observations changed integration inputs")
    return observation


def rollout(env, observation, arm, budget, grip, task, step, repeat, instruction,
            client, ref, np, retract_z, video_path, imageio):
    queue = collections.deque()
    states = [env.get_sim_state().copy()]
    actions, frames, queries, digests, seeds = [], [], [], [], []
    start_pos = np.array(observation["robot0_eef_pos"], copy=True)
    max_displacement = 0.0
    success = bool(env.check_success())
    stop_reason = "already_successful" if success else "deadline"
    for offset in range(budget):
        if success:
            break
        frames.append(np.ascontiguousarray(observation["agentview_image"][::-1, ::-1]))
        if arm != "continue" and offset < 5:
            action = np.zeros(7, dtype=np.float64)
            action[-1] = grip
            if arm == "retract":
                action[2] = retract_z
        else:
            if not queue:
                seed = policy_seed(task, step, repeat, offset)
                inputs = request(observation, instruction, seed, ref, np)
                result = client.infer(inputs)
                if result.get("misc_seed_protocol") != PROTOCOL or result.get("misc_policy_seed") != seed:
                    raise RuntimeError("Server did not acknowledge the requested policy seed")
                chunk = np.asarray(result["actions"])
                if chunk.ndim != 2 or chunk.shape[0] < 5 or chunk.shape[1] != 7 or not np.isfinite(chunk).all():
                    raise RuntimeError("Invalid policy action chunk")
                queries.append(offset)
                digests.append(input_digest(inputs, np))
                seeds.append(seed)
                queue.extend(chunk[:5].copy())
            action = queue.popleft()
        observation, _, done, _ = env.step(action.tolist())
        actions.append(np.array(action, copy=True))
        states.append(env.get_sim_state().copy())
        if not np.isfinite(states[-1]).all():
            raise RuntimeError("Nonfinite branch state")
        if arm != "continue" and offset < 5:
            distance = np.linalg.norm(observation["robot0_eef_pos"] - start_pos)
            max_displacement = max(max_displacement, float(distance))
        success = bool(env.check_success())
        if success or done:
            stop_reason = "success" if success else "environment_done"
            break
    if frames and video_path is not None:
        frames.append(np.ascontiguousarray(observation["agentview_image"][::-1, ::-1]))
        imageio.mimwrite(str(video_path), frames, fps=20)
    row = {"arm": arm, "repeat": repeat, "success": success, "steps": len(actions),
           "remaining_budget": budget, "stop_reason": stop_reason,
           "query_offsets": queries, "policy_seeds": seeds, "input_sha256": digests,
           "policy_queries": len(queries), "macro_steps": min(5, len(actions)) if arm != "continue" else 0,
           "macro_max_eef_displacement_m": max_displacement}
    return row, np.asarray(actions).reshape((-1, 7)), np.stack(states)


def duplicate_check(first, second, np, atol):
    left, la, ls = first
    right, ra, rs = second
    same_shapes = la.shape == ra.shape and ls.shape == rs.shape
    action_error = float(np.max(np.abs(la - ra))) if same_shapes and la.size else None
    state_error = float(np.max(np.abs(ls - rs))) if same_shapes else None
    matched = bool(same_shapes and left["input_sha256"] == right["input_sha256"]
                   and left["success"] == right["success"]
                   and (action_error is None or action_error <= 1e-7)
                   and state_error is not None and state_error <= atol)
    return {"matched": matched, "max_action_error": action_error, "max_state_error": state_error,
            "policy_inputs_identical": left["input_sha256"] == right["input_sha256"]}


def paired_summary(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["task_id"], row["checkpoint_step"], row["repeat"]), {})[row["arm"]] = row
    summary = {}
    for arm in ("hold", "retract"):
        pairs = [group for group in groups.values() if "continue" in group and arm in group]
        rescued = sum(not group["continue"]["success"] and group[arm]["success"] for group in pairs)
        harmed = sum(group["continue"]["success"] and not group[arm]["success"] for group in pairs)
        summary[arm] = {"paired_trials": len(pairs), "rescued": rescued, "harmed": harmed,
                        "net_success_difference": (rescued - harmed) / len(pairs) if pairs else None}
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path.home() / "misc/openpi")
    parser.add_argument("--audit-module", type=Path,
                        default=Path(__file__).with_name("checkpoint_audit_v2.py"))
    parser.add_argument("--cases", nargs="+", required=True, help="Selected source task:step checkpoints")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--retract-z", type=float, default=0.2, help="Normalized OSC +z command, not meters")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.repeats < 1 or not 0 < args.retract_z <= 0.3:
        raise ValueError("Use positive repeats and retract-z in (0, 0.3]")
    source = portability.validate_source(args)
    if source["suite"] != "libero_spatial" or source["replan_steps"] != 5:
        raise ValueError("This initial pilot supports spatial and five-step replanning only")
    cases = portability.choose_cases(source, args.cases)
    os.environ.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / "misc/libero-config"))
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.repo / "third_party/libero"))
    import imageio
    import mujoco
    import numpy as np
    import robosuite
    from libero.libero import benchmark
    from openpi_client.websocket_client_policy import WebsocketClientPolicy

    if mujoco.__version__ != source["mujoco"] or robosuite.__version__ != source["robosuite"]:
        raise RuntimeError("Simulation versions differ from source run")
    audit = portability.load_helper(args.audit_module)
    ref, source_hash = audit.load_reference(args.repo)
    if source_hash != source["upstream_evaluator_sha256"]:
        raise RuntimeError("Upstream evaluator changed")
    client = WebsocketClientPolicy(host=args.host, port=args.port)
    metadata = client.get_server_metadata()
    if metadata.get("misc_seed_protocol") != PROTOCOL or metadata.get("misc_config") != "pi05_libero":
        raise RuntimeError("Start serve_seeded_policy.py first; ordinary policy servers cannot control branch RNG")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = (args.output or Path.home() / "misc/runs" / ("recovery_pilot_" + timestamp)).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {"pilot_version": 1, "source_run": str(args.run), "cases": cases,
              "repeats": args.repeats, "server_metadata": metadata,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "budget": "220 minus checkpoint step; macro steps consume this same budget",
              "randomness": "same JAX request key at the same elapsed control offset within each pair",
              "retract_z_normalized": args.retract_z,
              "limitations": ["small selected correlated checkpoints", "no perturbations injected",
                              "no trained trigger", "no cross-machine evidence", "not publication evidence"],
              "controls": [], "rows": []}
    audit.write_json(output / "report.json", report)
    print("Output: {}".format(output), flush=True)
    suite = benchmark.get_benchmark_dict()[source["suite"]]()
    spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
    for case_index, (task_id, step) in enumerate(cases):
        np.random.seed(source["seed"])
        random.seed(source["seed"])
        task = suite.get_task(task_id)
        task_dir = args.run / "task_{:02d}".format(task_id)
        with (task_dir / "selected_snapshots.pkl").open("rb") as handle:
            snapshot = pickle.load(handle)[step]
        with np.load(str(task_dir / "reference.npz"), allow_pickle=False) as saved:
            prefix = saved["actions"][:step].copy()
            expected_state = saved["states"][step].copy()
            grip = float(saved["actions"][step - 1, -1])
        if step < 1 or step % 5 or not 5 < 220 - step:
            raise ValueError("Checkpoint must be a positive chunk boundary with time remaining")
        case_dir = output / "task_{:02d}_step_{:03d}".format(task_id, step)
        case_dir.mkdir()
        env, instruction = ref._get_libero_env(task, 256, source["seed"])
        try:
            controller = env.robots[0].controller
            if type(controller).__name__ != "OperationalSpaceController":
                raise RuntimeError("Recovery macro was designed for OSC_POSE")
            env.reset()
            env.set_init_state(suite.get_task_init_states(task_id)[source["init_state_id"]])
            for _ in range(source["settle_steps"]):
                observation, _, _, _ = env.step(ref.LIBERO_DUMMY_ACTION)
            for action in prefix:
                observation, _, done, _ = env.step(action.tolist())
                if done:
                    raise RuntimeError("Prefix unexpectedly ended before checkpoint")
            prefix_error = float(np.max(np.abs(env.get_sim_state() - expected_state)))
            prefix_digest = observation_digest(observation, np)
            restored = restored_observation(env, snapshot, audit, spec, mujoco, np)
            cached_matches = prefix_digest == observation_digest(restored, np)
            control = {"task_id": task_id, "checkpoint_step": step,
                       "prefix_max_state_error": prefix_error, "restored_observations_match_prefix": cached_matches,
                       "controller_output_min": np.asarray(controller.output_min).tolist(),
                       "controller_output_max": np.asarray(controller.output_max).tolist()}
            report["controls"].append(control)
            audit.write_json(output / "report.json", report)
            if prefix_error > source["atol"] or not cached_matches:
                raise RuntimeError("Checkpoint physics/observations failed prefix control; inspect report")
            for repeat in range(args.repeats):
                # Rotate execution order to reduce systematic order effects.
                shift = (case_index + repeat) % 3
                order = ARMS[shift:] + ARMS[:shift]
                for arm in order:
                    observation = restored_observation(env, snapshot, audit, spec, mujoco, np)
                    stem = "{}_repeat_{}".format(arm, repeat)
                    result = rollout(env, observation, arm, 220 - step, grip, task_id, step, repeat,
                                     instruction, client, ref, np, args.retract_z,
                                     case_dir / (stem + ".mp4"), imageio)
                    if arm == "continue" and repeat == 0:
                        observation = restored_observation(env, snapshot, audit, spec, mujoco, np)
                        duplicate = rollout(env, observation, arm, 220 - step, grip, task_id, step, repeat,
                                            instruction, client, ref, np, args.retract_z, None, imageio)
                        control["duplicate_continuation"] = duplicate_check(result, duplicate, np, source["atol"])
                        audit.write_json(output / "report.json", report)
                        if not control["duplicate_continuation"]["matched"]:
                            raise RuntimeError("New-query continuation is not reproducible; do not interpret outcomes")
                    row, actions, states = result
                    row.update({"task_id": task_id, "checkpoint_step": step})
                    np.savez_compressed(str(case_dir / (stem + ".npz")), actions=actions, states=states)
                    report["rows"].append(row)
                    audit.write_json(output / "report.json", report)
                    print("task={} step={} repeat={} arm={} success={} steps={} queries={}".format(
                        task_id, step, repeat, arm, row["success"], row["steps"], row["policy_queries"]), flush=True)
        finally:
            env.close()
    report["paired_summary"] = paired_summary(report["rows"])
    report["completed"] = True
    audit.write_json(output / "report.json", report)
    print(json.dumps(report["paired_summary"], indent=2), flush=True)
    print("PILOT COMPLETED. Inspect paired outcomes and videos; no efficacy claim is established.", flush=True)
    print("Report: {}".format(output / "report.json"), flush=True)


if __name__ == "__main__":
    main()

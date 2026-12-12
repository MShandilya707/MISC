#!/usr/bin/env python3
"""Version 2: audit fixed-action replay on one LIBERO installation.

Run with the separate LIBERO Python environment. A running openpi policy server
is needed only to collect the reference rollouts. Replays use recorded actions.
This is a diagnostic candidate snapshot protocol, not a universal checkpoint API.
No physical robot is contacted. Does not edit openpi or installed dependencies.

Unlike version 1, the integration protocol reapplies its saved inputs after
forward dynamics. Focused aav-sim trials found that the extra forward call alone
changed warmstart and diverged; reapplication matched 8/8 focused trials.
"""

import argparse
import collections
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pickle
import random
import subprocess
import sys
import traceback


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.home() / "misc/openpi")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--suite", default="libero_spatial")
    parser.add_argument("--task-ids", nargs="+", type=int, default=[0, 4, 7])
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--checkpoint-interval", type=int, default=5)
    parser.add_argument("--atol", type=float, default=1e-8)
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def json_default(value):
    if hasattr(value, "item"):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    raise TypeError("Cannot JSON-encode {}".format(type(value).__name__))


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, default=json_default, allow_nan=False))
    temporary.replace(path)


def simple_copy(value, np, depth=0):
    """Copy only plain state; never copy simulator handles or arbitrary objects."""
    if depth > 10:
        raise TypeError("nesting limit")
    if value is None or isinstance(value, (bool, int, float, str, bytes)):
        return value
    if isinstance(value, np.generic):
        return value.copy()
    if isinstance(value, np.ndarray) and not value.dtype.hasobject:
        return value.copy()
    if isinstance(value, (list, tuple)):
        values = [simple_copy(item, np, depth + 1) for item in value]
        return tuple(values) if isinstance(value, tuple) else values
    if isinstance(value, dict):
        if not all(isinstance(key, (str, int, float, bool, tuple)) for key in value):
            raise TypeError("non-plain dictionary keys")
        return {key: simple_copy(item, np, depth + 1) for key, item in value.items()}
    raise TypeError(type(value).__name__)


def runtime_objects(env):
    objects = {"environment": env.env}
    for index, robot in enumerate(env.robots):
        objects["robot/{}".format(index)] = robot
        controller = robot.controller
        objects["controller/{}".format(index)] = controller
        gripper = getattr(robot, "gripper", None)
        if gripper is not None:
            objects["gripper/{}".format(index)] = gripper
        for name in ("interpolator", "interpolator_pos", "interpolator_ori"):
            interpolator = getattr(controller, name, None)
            if interpolator is not None:
                objects["controller/{}/{}".format(index, name)] = interpolator
    for name, observable in getattr(env.env, "_observables", {}).items():
        objects["observable/{}".format(name)] = observable
    return objects


def capture_runtime(env, np):
    state, excluded = {}, {}
    for label, obj in runtime_objects(env).items():
        attrs, skipped, rngs = {}, {}, {}
        for name, value in vars(obj).items():
            if isinstance(value, np.random.RandomState):
                rngs[name] = ("RandomState", copy.deepcopy(value.get_state()))
            elif isinstance(value, np.random.Generator):
                rngs[name] = ("Generator", copy.deepcopy(value.bit_generator.state))
            elif isinstance(value, random.Random):
                rngs[name] = ("Random", copy.deepcopy(value.getstate()))
            else:
                try:
                    attrs[name] = simple_copy(value, np)
                except TypeError:
                    skipped[name] = type(value).__name__
        state[label] = {"attrs": attrs, "rngs": rngs}
        excluded[label] = skipped
    return state, excluded


def restore_runtime(env, saved, np):
    objects = runtime_objects(env)
    for label, entry in saved.items():
        if label not in objects:
            raise RuntimeError("Runtime object disappeared: {}".format(label))
        obj = objects[label]
        for name, value in entry["attrs"].items():
            setattr(obj, name, simple_copy(value, np))
        for name, (kind, value) in entry["rngs"].items():
            rng = getattr(obj, name)
            if kind == "Generator":
                rng.bit_generator.state = copy.deepcopy(value)
            elif kind == "RandomState":
                rng.set_state(copy.deepcopy(value))
            else:
                rng.setstate(copy.deepcopy(value))


def unwrap(wrapper, expected_type):
    if isinstance(wrapper, expected_type):
        return wrapper
    matches = [value for value in vars(wrapper).values() if isinstance(value, expected_type)]
    if len(matches) != 1:
        raise RuntimeError("Cannot identify native {} in {} (fields: {})".format(
            expected_type.__name__, type(wrapper).__name__, sorted(vars(wrapper))))
    return matches[0]


def native_handles(env, mujoco):
    return (unwrap(env.sim.model, mujoco.MjModel), unwrap(env.sim.data, mujoco.MjData))


def integration_state(model, data, spec, mujoco, np):
    state = np.empty(mujoco.mj_stateSize(model, spec), dtype=np.float64)
    mujoco.mj_getState(model, data, state, spec)
    return state


def model_fingerprint(model):
    """Selected structural/physical arrays, plus dimensions; not a complete XML hash."""
    digest = hashlib.sha256()
    digest.update(repr((model.nq, model.nv, model.nu, model.nbody, model.ngeom)).encode())
    for name in ("body_pos", "body_quat", "body_mass", "body_inertia", "geom_pos",
                 "geom_quat", "geom_size", "geom_friction", "jnt_range",
                 "actuator_gainprm", "actuator_biasprm"):
        digest.update(name.encode())
        digest.update(getattr(model, name).tobytes())
    return digest.hexdigest()


def contact_info(model, data, mujoco):
    pairs = []
    for index in range(data.ncon):
        contact = data.contact[index]
        names = [mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, int(geom))
                 or "unnamed" for geom in (contact.geom1, contact.geom2)]
        finger = ["finger" in name.lower() or "gripper" in name.lower() for name in names]
        if sum(finger) == 1:
            other = names[1] if finger[0] else names[0]
            if not other.lower().startswith(("robot", "gripper")):
                pairs.append(names)
    return {"total_contacts": int(data.ncon), "gripper_external_pairs": pairs}


def capture(env, spec, mujoco, np):
    model, data = native_handles(env, mujoco)
    runtime, excluded = capture_runtime(env, np)
    return {
        "legacy": env.get_sim_state().copy(),
        "integration": integration_state(model, data, spec, mujoco, np),
        "runtime": runtime,
        "excluded_runtime_fields": excluded,
        "numpy_rng": copy.deepcopy(np.random.get_state()),
        "python_rng": copy.deepcopy(random.getstate()),
        "model_fingerprint": model_fingerprint(model),
        "contact": contact_info(model, data, mujoco),
    }


def restore(env, snapshot, protocol, spec, mujoco, np):
    model, data = native_handles(env, mujoco)
    if model_fingerprint(model) != snapshot["model_fingerprint"]:
        raise RuntimeError("Model fingerprint changed; refusing to restore.")
    if protocol == "legacy_plus_runtime":
        env.set_init_state(snapshot["legacy"].copy())
    elif protocol == "integration_forward_reapply_plus_runtime":
        mujoco.mj_setState(model, data, snapshot["integration"], spec)
        mujoco.mj_forward(model, data)
        # Forward recomputes derived quantities, but can also modify warmstart
        # inputs. Put every integration-state input back before continuation.
        mujoco.mj_setState(model, data, snapshot["integration"], spec)
        readback = integration_state(model, data, spec, mujoco, np)
        if not np.array_equal(readback, snapshot["integration"]):
            raise RuntimeError("Integration inputs differ immediately after restoration")
    else:
        raise ValueError(protocol)
    restore_runtime(env, snapshot["runtime"], np)
    np.random.set_state(copy.deepcopy(snapshot["numpy_rng"]))
    random.setstate(copy.deepcopy(snapshot["python_rng"]))


def select_checkpoints(snapshots, length):
    available = [step for step in sorted(snapshots) if length - step >= 5]
    if not available:
        return []
    selected = {min(available, key=lambda step: abs(step - fraction * length))
                for fraction in (0.10, 0.35, 0.60, 0.85)}
    contacts = [step for step in available
                if snapshots[step]["contact"]["gripper_external_pairs"]]
    if contacts:
        selected.update((contacts[0], contacts[-1]))
    return sorted(selected)


def replay(env, snapshot, protocol, actions, expected, expected_success,
           spec, mujoco, np, atol, trace_path):
    restore(env, snapshot, protocol, spec, mujoco, np)
    immediate = float(np.max(np.abs(env.get_sim_state() - expected[0])))
    model, data = native_handles(env, mujoco)
    integration_error = None
    if protocol == "integration_forward_reapply_plus_runtime":
        integration_error = float(np.max(np.abs(
            integration_state(model, data, spec, mujoco, np) - snapshot["integration"])))
    observed = []
    replay_success = False
    for action in actions:
        _, _, done, _ = env.step(action.tolist())
        observed.append(env.get_sim_state().copy())
        replay_success = bool(env.check_success())
        if done:
            break
    actual = np.stack(observed)
    if not np.isfinite(actual).all():
        raise RuntimeError("Replay produced nonfinite state.")
    expected_tail = expected[1:len(actual) + 1]
    errors = np.abs(actual - expected_tail)
    nq = model.nq
    max_qpos = float(errors[:, 1:1 + nq].max())
    max_qvel = float(errors[:, 1 + nq:].max())
    complete = len(actual) == len(actions)
    success_match = replay_success == expected_success
    np.savez_compressed(trace_path, observed=actual, expected=expected_tail)
    return {
        "protocol": protocol,
        "scope": "same live environment; fixed recorded low-level action tail",
        "immediate_legacy_state_error": immediate,
        "immediate_integration_input_error": integration_error,
        "planned_steps": len(actions),
        "replayed_steps": len(actual),
        "max_time_error": float(errors[:, 0].max()),
        "first_step_state_error": float(errors[0].max()),
        "max_qpos_error": max_qpos,
        "max_qvel_error": max_qvel,
        "reference_success": expected_success,
        "replay_success": replay_success,
        "success_agrees": success_match,
        "same_tail_length": complete,
        "matched_within_tolerance": bool(immediate <= atol and errors.max() <= atol
                                          and complete and success_match),
    }


def load_reference(repo):
    path = repo / "examples/libero/main.py"
    spec = importlib.util.spec_from_file_location("openpi_reference_eval", str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, hashlib.sha256(path.read_bytes()).hexdigest()


def audit_task(args, suite, task_id, client, reference, output, spec, mujoco, np, imageio):
    task = suite.get_task(task_id)
    task_dir = output / "task_{:02d}".format(task_id)
    task_dir.mkdir()
    env, instruction = reference._get_libero_env(task, 256, args.seed)
    try:
        env.reset()
        observation = env.set_init_state(suite.get_task_init_states(task_id)[0])
        for _ in range(10):
            observation, _, _, _ = env.step(reference.LIBERO_DUMMY_ACTION)
        states = [env.get_sim_state().copy()]
        snapshots, actions, frames = {}, [], []
        queue = collections.deque()
        limits = {"libero_spatial": 220, "libero_object": 280,
                  "libero_goal": 300, "libero_10": 520, "libero_90": 400}
        success = False
        for step in range(limits[args.suite]):
            if not queue:
                if step % args.checkpoint_interval == 0:
                    snapshots[step] = capture(env, spec, mujoco, np)
                inputs = {
                    "observation/image": reference.image_tools.convert_to_uint8(
                        reference.image_tools.resize_with_pad(
                            np.ascontiguousarray(observation["agentview_image"][::-1, ::-1]), 224, 224)),
                    "observation/wrist_image": reference.image_tools.convert_to_uint8(
                        reference.image_tools.resize_with_pad(
                            np.ascontiguousarray(observation["robot0_eye_in_hand_image"][::-1, ::-1]), 224, 224)),
                    "observation/state": np.concatenate((
                        observation["robot0_eef_pos"],
                        reference._quat2axisangle(observation["robot0_eef_quat"].copy()),
                        observation["robot0_gripper_qpos"])),
                    "prompt": instruction,
                }
                chunk = np.asarray(client.infer(inputs)["actions"])
                if chunk.ndim != 2 or chunk.shape[0] < 5 or chunk.shape[1] != 7:
                    raise RuntimeError("Unexpected action chunk: {}".format(chunk.shape))
                if not np.isfinite(chunk).all():
                    raise RuntimeError("Policy returned nonfinite actions.")
                queue.extend(chunk[:5].copy())
            frames.append(np.ascontiguousarray(observation["agentview_image"][::-1, ::-1]))
            action = queue.popleft()
            observation, _, done, _ = env.step(action.tolist())
            actions.append(action.copy())
            states.append(env.get_sim_state().copy())
            success = bool(env.check_success())
            if done:
                break
        actions, states = np.stack(actions), np.stack(states)
        if not np.isfinite(states).all():
            raise RuntimeError("Reference rollout produced nonfinite state.")
        imageio.mimwrite(str(task_dir / "reference.mp4"), frames, fps=10)
        np.savez_compressed(task_dir / "reference.npz", actions=actions, states=states)
        selected = select_checkpoints(snapshots, len(actions))
        if not selected:
            raise RuntimeError("No checkpoint has at least five continuation steps.")
        with (task_dir / "selected_snapshots.pkl").open("wb") as handle:
            pickle.dump({step: snapshots[step] for step in selected}, handle, protocol=4)
        excluded = snapshots[selected[0]]["excluded_runtime_fields"]
        write_json(task_dir / "runtime_fields_not_copied.json", excluded)
        report = {"task_id": task_id, "instruction": instruction,
                  "reference_steps": len(actions), "reference_success": success,
                  "selected_checkpoints": selected,
                  "snapshots_with_gripper_external_contacts": sum(
                      bool(snapshot["contact"]["gripper_external_pairs"])
                      for snapshot in snapshots.values()), "replays": []}
        print("Task {}: reference success={}, steps={}, checkpoints={}".format(
            task_id, success, len(actions), selected), flush=True)
        write_json(task_dir / "report.json", report)
        for step in selected:
            for protocol in ("legacy_plus_runtime", "integration_forward_reapply_plus_runtime"):
                try:
                    result = replay(env, snapshots[step], protocol,
                                    actions[step:], states[step:], success,
                                    spec, mujoco, np, args.atol,
                                    task_dir / "replay_{}_{}.npz".format(step, protocol))
                except Exception:
                    result = {"protocol": protocol, "matched_within_tolerance": False,
                              "error": traceback.format_exc()}
                result["checkpoint_step"] = step
                result["contact_at_checkpoint"] = snapshots[step]["contact"]
                report["replays"].append(result)
                write_json(task_dir / "report.json", report)
                print("  step {:3d} {:26s}: match={} qpos={} qvel={} error={}".format(
                    step, protocol, result["matched_within_tolerance"],
                    result.get("max_qpos_error"), result.get("max_qvel_error"),
                    "yes" if "error" in result else "no"), flush=True)
        return report
    finally:
        env.close()


def main():
    args = parse_args()
    if args.checkpoint_interval <= 0 or args.checkpoint_interval % 5:
        raise ValueError("checkpoint-interval must be a positive multiple of five")
    if args.atol <= 0:
        raise ValueError("atol must be positive")
    repo = args.repo.expanduser().resolve()
    os.environ.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / "misc/libero-config"))
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(repo / "third_party/libero"))
    import imageio
    import mujoco
    import numpy as np
    import robosuite
    from libero.libero import benchmark
    from openpi_client.websocket_client_policy import WebsocketClientPolicy

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = (args.output or Path.home() / "misc/runs" / ("checkpoint_audit_" + timestamp)).expanduser()
    output.mkdir(parents=True, exist_ok=False)
    reference, source_hash = load_reference(repo)
    suite = benchmark.get_benchmark_dict()[args.suite]()
    if any(task_id < 0 or task_id >= suite.n_tasks for task_id in args.task_ids):
        raise ValueError("Invalid task ID for this suite")
    spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo),
                            capture_output=True, text=True, check=True).stdout.strip()
    report = {"audit_version": 2, "scope": "same-process, same-environment fixed-action replay",
              "integration_restore_sequence": "set integration inputs -> forward dynamics -> reapply integration inputs -> restore Python runtime/RNG",
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "not_tested": ["fresh environment / process", "cross-machine replay",
                             "new policy queries after restoration", "independent branch RNG control",
                             "physical recoverability / recovery interventions"],
              "snapshot_caveat": "Plain Python attributes are copied; unsupported objects are listed. This is a candidate protocol, not a complete-state guarantee.",
              "snapshots_file": "Pickle files contain only this run's own diagnostic snapshots; this tool never loads them.",
              "python": sys.version, "mujoco": mujoco.__version__,
              "robosuite": getattr(robosuite, "__version__", "unknown"),
              "openpi_commit": commit, "upstream_evaluator_sha256": source_hash,
              "declared_policy": "pi05_libero; verify against the running server",
              "suite": args.suite, "seed": args.seed, "init_state_id": 0,
              "atol": args.atol, "integration_spec": spec,
              "replan_steps": 5, "settle_steps": 10,
              "server": {"host": args.host, "port": args.port}, "tasks": []}
    write_json(output / "report.json", report)
    print("Output: {}".format(output), flush=True)
    client = WebsocketClientPolicy(host=args.host, port=args.port)
    for task_id in args.task_ids:
        np.random.seed(args.seed)
        random.seed(args.seed)
        task_report = audit_task(args, suite, task_id, client, reference,
                                 output, spec, mujoco, np, imageio)
        report["tasks"].append(task_report)
        write_json(output / "report.json", report)
    for protocol in ("legacy_plus_runtime", "integration_forward_reapply_plus_runtime"):
        rows = [row for task in report["tasks"] for row in task["replays"]
                if row["protocol"] == protocol]
        print("{}: {}/{} selected replays matched".format(
            protocol, sum(row["matched_within_tolerance"] for row in rows), len(rows)), flush=True)
    print("AUDIT COMPLETED. Inspect coverage and any mismatches; completion is not a pass.", flush=True)
    print("Report: {}".format(output / "report.json"), flush=True)


if __name__ == "__main__":
    main()

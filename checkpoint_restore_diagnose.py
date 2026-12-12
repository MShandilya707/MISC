#!/usr/bin/env python3
"""Diagnose restoration against saved actions; no policy server is required.

Each protocol/repeat uses a newly constructed LIBERO environment, reconstructs
the checkpoint with the saved action prefix, records an uninterrupted local
continuation, restores, and repeats that same action tail. Only own JSON/NPZ
outputs from checkpoint_audit.py are read; pickle files are never loaded.
"""

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random
import sys
import traceback


PROTOCOLS = ("integration_forward", "integration_no_forward", "integration_forward_reapply")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path.home() / "misc/openpi")
    parser.add_argument("--audit-module", type=Path,
                        default=Path(__file__).with_name("checkpoint_audit.py"))
    parser.add_argument("--cases", nargs="+", default=["0:40", "4:40", "4:50", "7:30"])
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def import_module(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def maximum_error(left, right, np):
    if left.shape != right.shape:
        raise ValueError("Array shapes differ: {} vs {}".format(left.shape, right.shape))
    return float(np.abs(left - right).max()) if left.size else 0.0


def engine_probe(data, np):
    names = ("qacc_warmstart", "ctrl", "act", "qacc", "qfrc_bias",
             "xpos", "xmat", "sensordata")
    return {name: np.asarray(getattr(data, name)).copy()
            for name in names if hasattr(data, name)}


def restore_candidate(env, snapshot, protocol, spec, audit, mujoco, np):
    model, data = audit.native_handles(env, mujoco)
    if audit.model_fingerprint(model) != snapshot["model_fingerprint"]:
        raise RuntimeError("Model fingerprint changed")
    mujoco.mj_setState(model, data, snapshot["integration"], spec)
    if protocol in ("integration_forward", "integration_forward_reapply"):
        mujoco.mj_forward(model, data)
    if protocol == "integration_forward_reapply":
        # Recompute derived quantities, then put every integration-state input
        # back, including solver warmstart. This is a hypothesis under test.
        mujoco.mj_setState(model, data, snapshot["integration"], spec)
    elif protocol not in ("integration_forward", "integration_no_forward"):
        raise ValueError(protocol)
    audit.restore_runtime(env, snapshot["runtime"], np)
    np.random.set_state(copy.deepcopy(snapshot["numpy_rng"]))
    random.setstate(copy.deepcopy(snapshot["python_rng"]))
    return model, data


def run_tail(env, actions, np):
    states = [env.get_sim_state().copy()]
    success = False
    for action in actions:
        _, _, done, _ = env.step(action.tolist())
        state = env.get_sim_state().copy()
        if not np.isfinite(state).all():
            raise RuntimeError("Nonfinite simulator state")
        states.append(state)
        success = bool(env.check_success())
        if done:
            break
    return np.stack(states), success


def joint_at(model, index, coordinate, mujoco, np):
    starts = np.asarray(model.jnt_qposadr if coordinate == "qpos" else model.jnt_dofadr)
    joint = int(np.searchsorted(starts, index, side="right") - 1)
    if joint < 0:
        return "unknown"
    return mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, joint) or "unnamed"


def compare(actual, expected, actual_success, expected_success, model, atol, mujoco, np):
    length = min(len(actual), len(expected))
    error = np.abs(actual[:length] - expected[:length])
    if not np.isfinite(error).all():
        raise RuntimeError("Nonfinite comparison")
    maxima = error.max(axis=1)
    bad = np.flatnonzero(maxima > atol)
    qpos_error = error[:, 1:1 + model.nq]
    qvel_error = error[:, 1 + model.nq:]
    position_index = int(np.unravel_index(qpos_error.argmax(), qpos_error.shape)[1])
    velocity_index = int(np.unravel_index(qvel_error.argmax(), qvel_error.shape)[1])
    return {
        "actual_steps": len(actual) - 1,
        "expected_steps": len(expected) - 1,
        "same_length": len(actual) == len(expected),
        "immediate_state_error": float(maxima[0]),
        "first_step_state_error": float(maxima[1]) if length > 1 else None,
        "first_difference_above_tolerance": int(bad[0]) if len(bad) else None,
        "max_state_error": float(maxima.max()),
        "max_qpos_error": float(qpos_error.max()),
        "max_qvel_error": float(qvel_error.max()),
        "worst_qpos_joint": joint_at(model, position_index, "qpos", mujoco, np),
        "worst_qvel_joint": joint_at(model, velocity_index, "qvel", mujoco, np),
        "actual_success": bool(actual_success),
        "expected_success": bool(expected_success),
        "success_agrees": bool(actual_success) == bool(expected_success),
        "matched": bool(len(actual) == len(expected) and not len(bad)
                        and bool(actual_success) == bool(expected_success)),
    }


def trial(args, original, task_id, step, protocol, repeat, audit,
          reference, suite, output, spec, mujoco, np):
    source = args.run / "task_{:02d}".format(task_id)
    original_task = json.loads((source / "report.json").read_text())
    with np.load(str(source / "reference.npz"), allow_pickle=False) as saved:
        actions = saved["actions"].copy()
        expected_original = saved["states"].copy()
    if not 0 <= step < len(actions) or step % original["replan_steps"]:
        raise ValueError("Checkpoint must be a recorded action-chunk boundary")
    task = suite.get_task(task_id)
    np.random.seed(original["seed"])
    random.seed(original["seed"])
    env, _ = reference._get_libero_env(task, 256, original["seed"])
    trial_name = "task_{:02d}_step_{:03d}_{}_repeat_{}".format(task_id, step, protocol, repeat)
    try:
        env.reset()
        env.set_init_state(suite.get_task_init_states(task_id)[original["init_state_id"]])
        for _ in range(original["settle_steps"]):
            env.step(reference.LIBERO_DUMMY_ACTION)
        prefix = [env.get_sim_state().copy()]
        for action in actions[:step]:
            _, _, done, _ = env.step(action.tolist())
            prefix.append(env.get_sim_state().copy())
            if done:
                raise RuntimeError("Reconstruction terminated before the checkpoint")
        prefix = np.stack(prefix)
        prefix_error = maximum_error(prefix, expected_original[:step + 1], np)
        model, data = audit.native_handles(env, mujoco)
        snapshot = audit.capture(env, spec, mujoco, np)
        reference_probe = engine_probe(data, np)
        audit.write_json(output / (trial_name + "_excluded_fields.json"),
                         snapshot["excluded_runtime_fields"])

        # This continuation is performed before any restore and is the local
        # golden control for this trial, not a policy-generated new trajectory.
        golden, golden_success = run_tail(env, actions[step:], np)
        original_comparison = compare(
            golden, expected_original[step:], golden_success,
            original_task["reference_success"], model, original["atol"], mujoco, np)

        model, data = restore_candidate(env, snapshot, protocol, spec, audit, mujoco, np)
        integration_readback = audit.integration_state(model, data, spec, mujoco, np)
        integration_error = maximum_error(integration_readback, snapshot["integration"], np)
        probe = engine_probe(data, np)
        probe_errors = {name: maximum_error(probe[name], saved_value, np)
                        for name, saved_value in reference_probe.items()}
        actual, success = run_tail(env, actions[step:], np)
        local = compare(actual, golden, success, golden_success,
                        model, original["atol"], mujoco, np)
        original_replay = compare(actual, expected_original[step:], success,
                                  original_task["reference_success"], model,
                                  original["atol"], mujoco, np)
        np.savez_compressed(output / (trial_name + ".npz"),
                            reconstructed_prefix=prefix, uninterrupted=golden,
                            replay=actual, original=expected_original[step:])
        row = {
            "task_id": task_id, "checkpoint_step": step, "protocol": protocol,
            "repeat": repeat, "fresh_environment": True,
            "prefix_max_error_vs_original": prefix_error,
            "prefix_matches_original": prefix_error <= original["atol"],
            "uninterrupted_vs_original": original_comparison,
            "integration_input_error_after_restore": integration_error,
            "native_field_errors_immediately_after_restore": probe_errors,
            "replay_vs_local_uninterrupted": local,
            "replay_vs_original": original_replay,
            "contact_at_checkpoint": snapshot["contact"],
            "all_controls_matched": bool(prefix_error <= original["atol"]
                                          and original_comparison["matched"]
                                          and local["matched"] and original_replay["matched"]),
        }
        audit.write_json(output / (trial_name + ".json"), row)
        return row
    finally:
        env.close()


def main():
    args = parse_args()
    args.run = args.run.expanduser().resolve()
    args.repo = args.repo.expanduser().resolve()
    if args.repeats < 1:
        raise ValueError("repeats must be positive")
    original = json.loads((args.run / "report.json").read_text())
    if original.get("audit_version") != 1:
        raise ValueError("Expected checkpoint_audit.py version-1 output")
    cases = [tuple(int(part) for part in case.split(":")) for case in args.cases]
    if any(len(case) != 2 for case in cases):
        raise ValueError("Cases must be task_id:checkpoint_step")
    os.environ.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / "misc/libero-config"))
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.repo / "third_party/libero"))
    import mujoco
    import numpy as np
    from libero.libero import benchmark
    audit = import_module(args.audit_module.expanduser().resolve(), "checkpoint_audit_helpers")
    reference, reference_hash = audit.load_reference(args.repo)
    if reference_hash != original["upstream_evaluator_sha256"]:
        raise RuntimeError("Upstream evaluator changed since the recorded run")
    suite = benchmark.get_benchmark_dict()[original["suite"]]()
    spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = (args.output or Path.home() / "misc/runs" / ("restore_diagnose_" + timestamp)).expanduser()
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "diagnostic_version": 1, "source_run": str(args.run),
        "scope": "new environment for every trial; reconstruct using saved actions; no policy queries",
        "hypothesis": "extra forward evaluation may alter integration inputs or derived caches",
        "not_established": ["cause of any mismatch before comparing results",
                            "portable/fresh-process checkpoints", "safe stochastic recoverability labels"],
        "atol": original["atol"], "mujoco": mujoco.__version__,
        "source_openpi_commit": original["openpi_commit"],
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": cases, "repeats": args.repeats, "trials": [],
    }
    audit.write_json(output / "report.json", report)
    print("Output: {}".format(output), flush=True)
    for task_id, step in cases:
        for repeat in range(1, args.repeats + 1):
            protocols = PROTOCOLS if repeat % 2 else tuple(reversed(PROTOCOLS))
            for protocol in protocols:
                try:
                    row = trial(args, original, task_id, step, protocol, repeat,
                                audit, reference, suite, output, spec, mujoco, np)
                    local = row["replay_vs_local_uninterrupted"]
                    print("task={} step={} repeat={} {}: prefix={} uninterrupted={} replay={} qpos={:.3g} qvel={:.3g} success_agrees={} warmstart_error={:.3g}".format(
                        task_id, step, repeat, protocol, row["prefix_matches_original"],
                        row["uninterrupted_vs_original"]["matched"], local["matched"],
                        local["max_qpos_error"], local["max_qvel_error"], local["success_agrees"],
                        row["native_field_errors_immediately_after_restore"].get("qacc_warmstart", 0.0)), flush=True)
                except Exception:
                    row = {"task_id": task_id, "checkpoint_step": step, "repeat": repeat,
                           "protocol": protocol, "all_controls_matched": False,
                           "error": traceback.format_exc()}
                    print(row["error"], flush=True)
                report["trials"].append(row)
                audit.write_json(output / "report.json", report)
    for protocol in PROTOCOLS:
        rows = [row for row in report["trials"] if row["protocol"] == protocol]
        local_matches = sum(row.get("replay_vs_local_uninterrupted", {}).get("matched", False)
                            for row in rows)
        complete = sum(row["all_controls_matched"] for row in rows)
        print("{}: local replay {}/{}; all controls {}/{}".format(
            protocol, local_matches, len(rows), complete, len(rows)), flush=True)
    print("DIAGNOSTIC COMPLETED; completion is not a pass.", flush=True)
    print("Report: {}".format(output / "report.json"), flush=True)


if __name__ == "__main__":
    main()

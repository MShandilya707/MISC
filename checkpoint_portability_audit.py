#!/usr/bin/env python3
"""Restore v2 diagnostic checkpoints in separate Python processes on one host.

Use only with the checkpoint_audit_v2 outputs you generated yourself: worker
processes read that run's own selected_snapshots.pkl. No policy server or model
inference is used. This does not establish cross-machine or image equivalence.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback


PROTOCOL = "integration_forward_reapply_plus_runtime"


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path.home() / "misc/openpi")
    parser.add_argument("--audit-module", type=Path,
                        default=Path(__file__).with_name("checkpoint_audit_v2.py"))
    parser.add_argument("--cases", nargs="+", help="Optional task:step subset; default all saved checkpoints")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    return parser.parse_args()


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False))
    temporary.replace(path)


def validate_source(args):
    args.run = args.run.expanduser().resolve()
    args.repo = args.repo.expanduser().resolve()
    args.audit_module = args.audit_module.expanduser().resolve()
    source = json.loads((args.run / "report.json").read_text())
    if source.get("audit_version") != 2:
        raise ValueError("Use the version-2 audit run, not the original version-1 run")
    helper_hash = hashlib.sha256(args.audit_module.read_bytes()).hexdigest()
    if helper_hash != source.get("script_sha256"):
        raise ValueError("The v2 audit helper differs from the file that generated this run")
    current_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(args.repo),
                                    capture_output=True, text=True, check=True).stdout.strip()
    if current_commit != source["openpi_commit"]:
        raise ValueError("openpi checkout differs from the source run")
    return source


def available_cases(source):
    return [(int(task["task_id"]), int(step)) for task in source["tasks"]
            for step in task["selected_checkpoints"]]


def choose_cases(source, requested):
    available = available_cases(source)
    if requested is None:
        return available
    cases = [tuple(int(value) for value in item.split(":")) for item in requested]
    if any(len(case) != 2 or case not in available for case in cases):
        raise ValueError("Every requested case must be a selected checkpoint in the source run")
    if len(set(cases)) != len(cases):
        raise ValueError("Duplicate cases are not independent tests")
    return cases


def load_helper(path):
    spec = importlib.util.spec_from_file_location("checkpoint_portability_helpers", str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def worker(args, source):
    # Load only this project's own diagnostic snapshots, after checking source
    # version and helper hash. This is not an untrusted checkpoint import tool.
    import pickle
    import random

    task_id, step = (int(value) for value in args.worker.split(":"))
    if (task_id, step) not in available_cases(source):
        raise ValueError("Worker checkpoint is not in the source run")
    output = args.output.resolve()
    result_path = output / "task_{:02d}_step_{:03d}.json".format(task_id, step)
    row = {"task_id": task_id, "checkpoint_step": step, "worker_pid": os.getpid(),
           "protocol": PROTOCOL, "matched_within_tolerance": False}
    env = None
    try:
        os.environ.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / "misc/libero-config"))
        os.environ.setdefault("MUJOCO_GL", "egl")
        os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
        sys.path.insert(0, str(args.repo / "third_party/libero"))
        import mujoco
        import numpy as np
        import robosuite
        from libero.libero import benchmark

        if mujoco.__version__ != source["mujoco"]:
            raise ValueError("MuJoCo version differs from the source run")
        if getattr(robosuite, "__version__", "unknown") != source["robosuite"]:
            raise ValueError("robosuite version differs from the source run")
        audit = load_helper(args.audit_module)
        reference, source_hash = audit.load_reference(args.repo)
        if source_hash != source["upstream_evaluator_sha256"]:
            raise ValueError("Upstream evaluator differs from the source run")
        suite = benchmark.get_benchmark_dict()[source["suite"]]()
        task = suite.get_task(task_id)
        task_dir = args.run / "task_{:02d}".format(task_id)
        task_report = json.loads((task_dir / "report.json").read_text())
        with (task_dir / "selected_snapshots.pkl").open("rb") as handle:
            snapshots = pickle.load(handle)
        snapshot = snapshots[step]
        del snapshots
        with np.load(str(task_dir / "reference.npz"), allow_pickle=False) as saved:
            actions = saved["actions"][step:].copy()
            expected = saved["states"][step:].copy()
        if not len(actions) or len(expected) != len(actions) + 1:
            raise ValueError("Invalid source continuation length")
        np.random.seed(source["seed"])
        random.seed(source["seed"])
        env, _ = reference._get_libero_env(task, 256, source["seed"])
        env.reset()
        env.set_init_state(suite.get_task_init_states(task_id)[source["init_state_id"]])
        # Materialize controller/observable bookkeeping before importing it.
        # These are initialization steps, not part of the resumed time budget.
        for _ in range(source["settle_steps"]):
            env.step(reference.LIBERO_DUMMY_ACTION)
        spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
        result = audit.replay(
            env, snapshot, PROTOCOL, actions, expected,
            task_report["reference_success"], spec, mujoco, np,
            source["atol"], output / "task_{:02d}_step_{:03d}.npz".format(task_id, step))
        row.update(result)
        row["scope"] = "saved checkpoint loaded in a fresh Python process/environment on the same host"
        row["python"] = sys.version
    except Exception:
        row["error"] = traceback.format_exc()
    finally:
        if env is not None:
            try:
                env.close()
            except Exception:
                row["cleanup_error"] = traceback.format_exc()
                row["matched_within_tolerance"] = False
    write_json(result_path, row)
    print(json.dumps(row, indent=2), flush=True)
    return 0 if row["matched_within_tolerance"] else 1


def parent(args, source):
    cases = choose_cases(source, args.cases)
    if not cases:
        raise ValueError("No saved checkpoints to test")
    if args.timeout <= 0:
        raise ValueError("timeout must be positive")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = (args.output or Path.home() / "misc/runs" / ("portability_audit_" + timestamp)).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "portability_audit_version": 1, "source_run": str(args.run),
        "scope": "fresh child process and environment per checkpoint, same host/software",
        "not_tested": ["different computer/GPU", "image or observation equivalence",
                       "new stochastic policy queries", "recovery interventions"],
        "parent_pid": os.getpid(), "atol": source["atol"], "cases": cases,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "results": [],
    }
    write_json(output / "report.json", report)
    print("Output: {}".format(output), flush=True)
    for number, (task_id, step) in enumerate(cases, 1):
        stem = "task_{:02d}_step_{:03d}".format(task_id, step)
        command = [sys.executable, "-u", str(Path(__file__).resolve()),
                   "--run", str(args.run), "--repo", str(args.repo),
                   "--audit-module", str(args.audit_module), "--output", str(output),
                   "--worker", "{}:{}".format(task_id, step)]
        print("[{}/{}] fresh process: task={} step={}".format(number, len(cases), task_id, step), flush=True)
        try:
            with (output / (stem + ".log")).open("w") as log:
                process = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                         timeout=args.timeout, check=False)
            result_path = output / (stem + ".json")
            if result_path.exists():
                row = json.loads(result_path.read_text())
            else:
                row = {"task_id": task_id, "checkpoint_step": step,
                       "matched_within_tolerance": False,
                       "error": "Worker produced no result; inspect its log"}
            row["return_code"] = process.returncode
            if process.returncode != 0:
                row["matched_within_tolerance"] = False
        except subprocess.TimeoutExpired:
            row = {"task_id": task_id, "checkpoint_step": step,
                   "matched_within_tolerance": False, "error": "Worker timed out"}
        except Exception:
            row = {"task_id": task_id, "checkpoint_step": step,
                   "matched_within_tolerance": False, "error": traceback.format_exc()}
        report["results"].append(row)
        write_json(output / "report.json", report)
        error_message = row.get("error") or row.get("cleanup_error") or "no"
        print("  match={} qpos={} qvel={} success_agrees={} error={}".format(
            row["matched_within_tolerance"], row.get("max_qpos_error"),
            row.get("max_qvel_error"), row.get("success_agrees"),
            error_message.splitlines()[-1]), flush=True)
    matches = sum(row["matched_within_tolerance"] for row in report["results"])
    report["matched"] = matches
    report["total"] = len(cases)
    report["all_selected_checkpoints_matched"] = matches == len(cases)
    write_json(output / "report.json", report)
    print("Fresh-process replay: {}/{} matched".format(matches, len(cases)), flush=True)
    print("Report: {}".format(output / "report.json"), flush=True)
    return 0 if matches == len(cases) else 1


def main():
    args = arguments()
    source = validate_source(args)
    return worker(args, source) if args.worker else parent(args, source)


if __name__ == "__main__":
    sys.exit(main())

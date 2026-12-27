#!/usr/bin/env python3
"""Collect policy-only runs for failure detection, with one injected fault each.

Every run saves what a detector may see (joint and gripper readings, actions,
both camera images and the planned actions at every policy query) and, kept
apart, the label and the fault details used only for analysis.

Faults:
  none   the policy runs unchanged
  nudge  the object to be picked jumps when the gripper first closes
  drop   the gripper is forced open for a while after it first closes
  goal   the place to put the object jumps some steps after the first close
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import sys

import branch_fault_recovery as branch
import live_detect

FAULTS = ("none", "nudge", "drop", "goal")
# Settings that may differ between a run and its resumption.
FREE_SETTINGS = ("faults", "tasks", "inits", "port")


class NoFault:
    close_step = fired_step = None

    def disturb(self, requested, step):
        pass

    def apply(self, requested, step, np):
        return np.array(requested, dtype=float), False


class DelayedMove(NoFault):
    """Move something once, `delay` steps after the first close command."""

    def __init__(self, move, delay):
        self.move, self.delay = move, delay

    def disturb(self, requested, step):
        if self.close_step is None and requested[-1] > 0.5:
            self.close_step = step
        if self.fired_step is None and self.close_step is not None and step >= self.close_step + self.delay:
            self.fired_step = step
            self.move()


class Drop(branch.Dropout):
    fired_step = None

    def apply(self, requested, step, np):
        applied, active = super().apply(requested, step, np)
        if active and self.fired_step is None:
            self.fired_step = step
        return applied, active


def run_case(env, observation, query, fault, np, deadline, monitor=None):
    """One policy run. Returns (row, arrays to save)."""
    queries, history = [], []

    def recorded(step, observation):
        chunk, images = query(step, observation)
        if monitor is not None and monitor.check(step, history, observation,
                                                 images.get("misc_features"), images.get("misc_feature_ms")):
            print("ALARM at step {}".format(step), flush=True)   # warn only; the run continues
        queries.append((step, images["observation/image"].copy(),
                        images["observation/wrist_image"].copy(), np.array(chunk, copy=True)))
        return chunk, str(step)

    row = branch.run_segment(env, observation, 0, recorded, np, fault=fault,
                             deadline=deadline, history=history)[0]
    saved = {key: np.stack([record[key] for record in history]) for key in history[0]}
    for index, key in enumerate(("query_step", "query_image", "query_wrist_image", "query_chunk")):
        saved[key] = np.stack([record[index] for record in queries])
    return row, saved


def case_name(fault, task, init):
    return "{}_task_{:02d}_init_{:03d}".format(fault, task, init)


def save_case(output, name, arrays, label, np):
    """Write the data first and the label last, so a label means the case is complete."""
    partial = output / (name + ".partial.npz")
    np.savez_compressed(str(partial), **arrays)
    os.replace(str(partial), str(output / (name + ".npz")))
    temporary = output / (name + ".json.partial")
    temporary.write_text(json.dumps(label, indent=2))
    os.replace(str(temporary), str(output / (name + ".json")))


def check_settings(output, settings, script_sha256):
    """Refuse to mix runs made by a different script or different settings."""
    path = output / "settings.json"
    fixed = {k: v for k, v in settings.items() if k not in FREE_SETTINGS}
    fixed["script_sha256"] = script_sha256
    if path.exists():
        if json.loads(path.read_text()) != fixed:
            raise RuntimeError("{} was made with another script or settings; use a new --output".format(output))
    else:
        path.write_text(json.dumps(fixed, indent=2))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--faults", nargs="+", choices=FAULTS, default=list(FAULTS))
    parser.add_argument("--tasks", nargs="+", type=int, default=list(range(10)))
    parser.add_argument("--inits", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path.home() / "misc/openpi")
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--deadline", type=int, default=330)
    parser.add_argument("--nudge-distance", type=float, default=0.06)
    parser.add_argument("--goal-distance", type=float, default=0.10)
    parser.add_argument("--goal-delay", type=int, default=20)
    parser.add_argument("--drop-delay", type=int, default=20)
    parser.add_argument("--drop-duration", type=int, default=30)
    parser.add_argument("--monitor", type=Path, help="model file from live_detect.py train")
    args = parser.parse_args(argv)
    for distance in (args.nudge_distance, args.goal_distance):
        if not 0 <= distance <= 0.15:
            parser.error("distances must be in [0, 0.15] metres")
    return args


def make_fault(kind, env, task, init, args, np, details):
    if kind == "none":
        return NoFault()
    if kind == "drop":
        return Drop(args.drop_delay, args.drop_duration)
    goals = env.env.parsed_problem["goal_state"]
    if len(goals) != 1 or goals[0][0].lower() != "on":
        raise RuntimeError("This fault needs a single 'on' goal")
    target = goals[0][1] if kind == "nudge" else goals[0][2]
    if target not in env.env.objects_dict:
        raise RuntimeError("{} is not a movable object".format(target))
    joint = env.env.objects_dict[target].joints[0]
    distance = args.nudge_distance if kind == "nudge" else args.goal_distance
    offset = branch.nudge_offset(task, init, distance, np)
    details.update({"object": target, "offset_m": offset.tolist()})

    def move():
        pose = np.array(env.env.sim.data.get_joint_qpos(joint), copy=True)
        details["position_before_m"] = pose[:3].tolist()
        pose[:2] += offset
        env.env.sim.data.set_joint_qpos(joint, pose)
        env.env.sim.forward()

    return DelayedMove(move, 0 if kind == "nudge" else args.goal_delay)


def main(argv=None):
    args = parse_args(argv)
    os.environ.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / "misc/libero-config"))
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.repo / "third_party/libero"))
    import numpy as np
    from libero.libero import benchmark
    from openpi_client.websocket_client_policy import WebsocketClientPolicy

    code = Path(__file__).resolve().parent
    audit = branch.portability.load_helper(code / "checkpoint_audit_v2.py")
    ref, evaluator_hash = audit.load_reference(args.repo)
    client = WebsocketClientPolicy(host="127.0.0.1", port=args.port)
    if client.get_server_metadata().get("misc_seed_protocol") != branch.shared.PROTOCOL:
        raise RuntimeError("Start serve_seeded_policy.py; the ordinary server cannot fix the policy seed")

    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    settings = {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items() if k != "output"}
    script = hashlib.sha256(Path(__file__).read_bytes()
                            + Path(branch.__file__).read_bytes()).hexdigest()
    model = None
    if args.monitor:
        model = live_detect.load_model(args.monitor)
        settings["monitor_sha256"] = hashlib.sha256(args.monitor.read_bytes()
                                                    + Path(live_detect.__file__).read_bytes()).hexdigest()
    check_settings(output, settings, script)

    suite = benchmark.get_benchmark_dict()["libero_spatial"]()
    for init in args.inits:
        for task in args.tasks:
            for kind in args.faults:
                name = case_name(kind, task, init)
                if (output / (name + ".json")).exists():
                    continue
                np.random.seed(args.seed)
                random.seed(args.seed)
                env, instruction = ref._get_libero_env(suite.get_task(task), 256, args.seed)
                try:
                    def query(step, observation):
                        seed = branch.policy_seed(task, init, step)
                        inputs = branch.shared.request(observation, instruction, seed, ref, np)
                        response = client.infer(inputs)
                        if response.get("misc_policy_seed") != seed:
                            raise RuntimeError("Server did not acknowledge the policy seed")
                        chunk = np.asarray(response["actions"])
                        if chunk.ndim != 2 or chunk.shape[0] < branch.CHUNK or chunk.shape[1] != 7 \
                                or not np.isfinite(chunk).all():
                            raise RuntimeError("Invalid policy action chunk")
                        for key in ("misc_features", "misc_feature_ms"):
                            if key in response:
                                inputs[key] = response[key]
                        return chunk, inputs

                    env.reset()
                    env.set_init_state(suite.get_task_init_states(task)[init])
                    for _ in range(10):
                        observation, _, _, _ = env.step(ref.LIBERO_DUMMY_ACTION)
                    details = {}
                    fault = make_fault(kind, env, task, init, args, np, details)
                    monitor = live_detect.Monitor(model, task) if model else None
                    row, arrays = run_case(env, observation, query, fault, np, args.deadline, monitor)
                    label = {"fault": kind, "task_id": task, "init_state_id": init,
                             "instruction": instruction, "success": row["success"],
                             "end_step": row["end_step"], "stop_reason": row["stop_reason"],
                             "analysis_only": dict(details, close_step=fault.close_step,
                                                   fault_step=fault.fired_step),
                             "evaluator_sha256": evaluator_hash,
                             "finished_utc": datetime.now(timezone.utc).isoformat()}
                    if monitor:
                        label["monitor"] = monitor.result(fault.fired_step)
                    save_case(output, name, arrays, label, np)
                    print("task={} init={} fault={} success={} steps={} fired={}".format(
                        task, init, kind, row["success"], row["end_step"], fault.fired_step), flush=True)
                finally:
                    env.close()

    labels = [json.loads(p.read_text()) for p in sorted(output.glob("*.json")) if p.name != "settings.json"]
    for kind in args.faults:
        mine = [x for x in labels if x["fault"] == kind]
        print("SUMMARY fault={} runs={} failures={} fault_never_fired={}".format(
            kind, len(mine), sum(not x["success"] for x in mine),
            0 if kind == "none" else sum(x["analysis_only"]["fault_step"] is None for x in mine)), flush=True)


if __name__ == "__main__":
    main()

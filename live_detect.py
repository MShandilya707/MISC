#!/usr/bin/env python3
"""The logistic readings detector, running live beside the policy.

  train   (laptop) fit on the packed runs and save weights and alarm threshold
  report  (anywhere) summarise the runs made with `collect_detection.py --monitor`

Running live needs NumPy only. At each policy query the monitor sees the task,
the time, the gripper and arm readings up to now and the actions already taken.
"""

import argparse
import json
from pathlib import Path
import time

import numpy as np

FIRST, DEADLINE, IN_A_ROW = 30, 330, 3
CONTROL_HZ = 20          # LIBERO's control rate: the policy is queried every 5 steps


def readings(pos, quat, gripper, actions, t, task):
    """Inputs at step t: sensed values up to t and actions before t."""
    width = np.abs(gripper[:t + 1, 0] - gripper[:t + 1, 1])
    past = actions[:t]
    return np.concatenate([
        [t / DEADLINE, (t / DEADLINE) ** 2], pos[t], quat[t], gripper[t], [width[t]],
        pos[t] - pos[t - 10], pos[t] - pos[t - 20], [width[t] - width[t - 10], width[t] - width[t - 20]],
        past[-10:].mean(0), past[-10:].std(0), past[-30:].mean(0),
        [width[-30:].min(), width[-30:].max()], np.eye(10)[task]])


class Monitor:
    """One per run. Call check() at every policy query, before the next action."""

    def __init__(self, model, task):
        self.model, self.task = model, task
        self.recent, self.alarm_step = [], None
        self.checks = []                      # (step, risk, milliseconds)

    def check(self, step, history, observation):
        """`history` holds one record per step already taken; `observation` is the current one."""
        if step < FIRST:
            return False
        started = time.perf_counter()
        if len(history) != step:
            raise RuntimeError("History has {} records at step {}".format(len(history), step))
        pos, quat, gripper = (np.stack([r[key] for r in history] + [observation[key]])
                              for key in ("robot0_eef_pos", "robot0_eef_quat", "robot0_gripper_qpos"))
        actions = np.stack([r["requested_action"] for r in history])
        x = readings(pos, quat, gripper, actions, step, self.task)
        m = self.model
        logit = ((x - m["mean"]) / m["scale"]) @ m["weights"][:-1] + m["weights"][-1]
        risk = float(np.exp(-np.logaddexp(0, -logit)))
        self.recent = (self.recent + [risk])[-IN_A_ROW:]
        new = (self.alarm_step is None and len(self.recent) == IN_A_ROW
               and min(self.recent) >= float(m["threshold"]))
        if new:
            self.alarm_step = step
        self.checks.append((step, risk, 1000 * (time.perf_counter() - started)))
        return new

    def result(self, fault_step):
        ms = [c[2] for c in self.checks]
        return {"alarm_step": self.alarm_step, "checks": len(ms),
                "steps_after_fault": (None if self.alarm_step is None or fault_step is None
                                      else self.alarm_step - fault_step),
                "median_check_ms": float(np.median(ms)) if ms else None,
                "max_check_ms": float(max(ms)) if ms else None,
                "risk": [[c[0], round(c[1], 6)] for c in self.checks]}


def load_model(path):
    with np.load(str(path)) as data:
        return {key: data[key] for key in data.files}


def train(packed, output, budget):
    """Same model and threshold rule as detect_eval, fitted on every packed run."""
    import detect_eval as de
    import realtime_monitor as rm

    runs, _ = de.load(packed)
    every = list(range(len(runs)))
    on_train, _ = de.risks("logistic readings", runs, every, [])
    threshold = rm.threshold_for([rm.alarm_score(r, IN_A_ROW) for r in on_train],
                                 [r["failed"] for r in runs], budget)
    x = np.vstack([r["x"] for r in runs])
    y = np.concatenate([np.full(len(r["times"]), float(r["failed"])) for r in runs])
    fitted = rm.fit(runs)
    np.savez(str(output), mean=fitted.mean, scale=fitted.scale, weights=fitted.weights,
             threshold=threshold, budget=budget)
    print("trained on {} runs ({} failed), {} checks; threshold {:.4f} for {:.0%} interruptions".format(
        len(runs), int(sum(r["failed"] for r in runs)), len(y), threshold, budget))
    return x


def summarise(labels):
    """Per fault: failures caught, good runs interrupted, timing."""
    out = {}
    for fault in sorted({x["fault"] for x in labels}) + ["all"]:
        mine = [x for x in labels if fault in ("all", x["fault"])]
        failed = [x["monitor"] for x in mine if not x["success"]]
        fine = [x["monitor"] for x in mine if x["success"]]
        caught = [m for m in failed if m["alarm_step"] is not None]
        delays = [m["steps_after_fault"] for m in caught if m["steps_after_fault"] is not None]
        out[fault] = {
            "failures": len(failed), "caught": len(caught),
            "successes": len(fine), "interrupted": sum(m["alarm_step"] is not None for m in fine),
            "median_alarm_step": float(np.median([m["alarm_step"] for m in caught])) if caught else None,
            "median_steps_after_fault": float(np.median(delays)) if delays else None,
            "alarms_before_fault": sum(d < 0 for d in delays)}
    checks = [x["monitor"] for x in labels if x["monitor"]["checks"]]
    out["timing"] = {"median_check_ms": float(np.median([m["median_check_ms"] for m in checks])),
                     "slowest_check_ms": float(max(m["max_check_ms"] for m in checks)),
                     "time_between_checks_ms": 5 * 1000 / CONTROL_HZ}
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command")
    fit = commands.add_parser("train")
    fit.add_argument("packed", type=Path)
    fit.add_argument("--output", type=Path, required=True)
    fit.add_argument("--budget", type=float, default=0.05)
    report = commands.add_parser("report")
    report.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    if args.command == "train":
        train(args.packed, args.output, args.budget)
    elif args.command == "report":
        labels = [json.loads(p.read_text()) for p in sorted(args.folder.glob("*.json"))
                  if p.name != "settings.json"]
        for name, values in summarise(labels).items():
            print(name, "  ".join("{}={}".format(k, v) for k, v in values.items()))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

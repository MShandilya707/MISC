#!/usr/bin/env python3
"""The logistic readings detector, running live beside the policy.

  train   (laptop) fit on the packed runs and save weights and alarm threshold
  report  (anywhere) summarise the runs made with `collect_detection.py --monitor`
  compare (anywhere) replay a readings model on those runs, side by side

Running live needs NumPy only. At each policy query the monitor sees the task,
the time, the gripper and arm readings up to now and the actions already taken.
A model trained with --features also uses the policy's internal features, sent by
`serve_seeded_policy.py --features`.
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
        self.feature_ms = []                  # server time to produce the features

    def check(self, step, history, observation, features=None, feature_ms=None):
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
        if "basis" in m:
            if features is None:
                raise RuntimeError("This model needs the server started with --features")
            flat = np.asarray(features, dtype=np.float32).reshape(-1)
            x = np.hstack([x, (flat - m["feature_mean"]) @ m["basis"]])
            if feature_ms is not None:
                self.feature_ms.append(float(feature_ms))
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
                "median_feature_ms": float(np.median(self.feature_ms)) if self.feature_ms else None,
                "max_feature_ms": float(max(self.feature_ms)) if self.feature_ms else None,
                "risk": [[c[0], round(c[1], 6)] for c in self.checks]}


def load_model(path):
    with np.load(str(path)) as data:
        return {key: data[key] for key in data.files}


def train(packed, output, budget, features=None, components=128):
    """Same model and threshold rule as detect_eval, fitted on every packed run."""
    import detect_eval as de
    import realtime_monitor as rm

    extra = {}
    if features is None:
        runs, _ = de.load(packed)
    else:
        import combine_eval
        import safe_eval

        loaded = safe_eval.load(packed, features)
        mean, basis = combine_eval.policy_basis(loaded, range(len(loaded)), components)
        extra = {"feature_mean": mean.numpy(), "basis": basis.numpy()}
        runs = combine_eval.add_policy(loaded, range(len(loaded)), components)
    every = list(range(len(runs)))
    on_train, _ = de.risks("logistic readings", runs, every, [])
    threshold = rm.threshold_for([rm.alarm_score(r, IN_A_ROW) for r in on_train],
                                 [r["failed"] for r in runs], budget)
    x = np.vstack([r["x"] for r in runs])
    y = np.concatenate([np.full(len(r["times"]), float(r["failed"])) for r in runs])
    fitted = rm.fit(runs)
    np.savez(str(output), mean=fitted.mean, scale=fitted.scale, weights=fitted.weights,
             threshold=threshold, budget=budget, **extra)
    print("trained on {} runs ({} failed), {} checks; threshold {:.4f} for {:.0%} interruptions".format(
        len(runs), int(sum(r["failed"] for r in runs)), len(y), threshold, budget))
    if features is not None:
        print("replayed one check at a time: {} of {} runs give a different alarm".format(
            replay(packed, loaded, load_model(output), runs, fitted), len(runs)))


def replay(packed, loaded, model, runs, fitted):
    """Feed saved runs through Monitor and count alarms that differ from the offline ones."""
    import realtime_monitor as rm

    keys = ("robot0_eef_pos", "robot0_eef_quat", "robot0_gripper_qpos")
    with np.load(str(packed)) as data:
        z = {k: data[k] for k in keys + ("step_offsets", "requested_action")}
    different = 0
    for i, run in enumerate(runs):
        s = slice(z["step_offsets"][i], z["step_offsets"][i + 1])
        arrays, actions = {k: z[k][s] for k in keys}, z["requested_action"][s]
        monitor, history = Monitor(model, run["task"]), []
        by_step = dict(zip(run["times"].tolist(), loaded[i]["policy"]))
        for step in range(len(actions)):
            observation = {k: arrays[k][step] for k in keys}
            if step % 5 == 0:
                monitor.check(step, history, observation, by_step.get(step))
            history.append(dict(observation, requested_action=actions[step]))
        offline = rm.first_alarm(rm.alarm_score(fitted(run["x"]), IN_A_ROW), run["times"],
                                 float(model["threshold"]))
        different += offline != monitor.alarm_step
    return different


def replay_folder(folder, model):
    """The same labels, with `monitor` replaced by what `model` would have said on the saved run."""
    keys = ("robot0_eef_pos", "robot0_eef_quat", "robot0_gripper_qpos")
    out = []
    for path in sorted(folder.glob("*.json")):
        if path.name == "settings.json":
            continue
        label = json.loads(path.read_text())
        with np.load(str(path.with_suffix(".npz"))) as data:
            arrays, actions = {k: data[k] for k in keys}, data["requested_action"]
        monitor, history = Monitor(model, label["task_id"]), []
        for step in range(len(actions)):
            observation = {k: arrays[k][step] for k in keys}
            if step % 5 == 0:
                monitor.check(step, history, observation)
            history.append(dict(observation, requested_action=actions[step]))
        out.append(dict(label, monitor=monitor.result(label["analysis_only"]["fault_step"])))
    return out


def time_limit(labels, limit):
    """The same labels, with `monitor` replaced by a plain time limit at the same checks."""
    out = []
    for label in labels:
        alarm = next((t for t in range(FIRST, label["end_step"], 5) if t >= limit), None)
        fault = label["analysis_only"]["fault_step"]
        out.append(dict(label, monitor={
            "alarm_step": alarm, "checks": 0,
            "steps_after_fault": None if alarm is None or fault is None else alarm - fault,
            "median_check_ms": None, "max_check_ms": None}))
    return out


def paired(live, other, draws=2000):
    """Live detector against the replayed one on the same failed runs, resampling whole tasks."""
    step = lambda x: DEADLINE if x["monitor"]["alarm_step"] is None else x["monitor"]["alarm_step"]
    tasks = sorted({x["task_id"] for x in live})
    totals = np.array([[sum(step(b) - step(a) for a, b in zip(live, other)
                            if a["task_id"] == t and not a["success"]),
                        sum(a["task_id"] == t and not a["success"] for a in live)] for t in tasks], float)
    rng = np.random.default_rng(0)
    sample = totals[rng.integers(0, len(tasks), (draws, len(tasks)))].sum(1)
    sample = sample[sample[:, 1] > 0]
    low, high = np.percentile(sample[:, 0] / sample[:, 1], [2.5, 97.5])
    return float(totals[:, 0].sum() / totals[:, 1].sum()), float(low), float(high)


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
    if not checks:
        return out
    out["timing"] = {"median_check_ms": float(np.median([m["median_check_ms"] for m in checks])),
                     "slowest_check_ms": float(max(m["max_check_ms"] for m in checks)),
                     "time_between_checks_ms": 5 * 1000 / CONTROL_HZ}
    featured = [m for m in checks if m.get("median_feature_ms") is not None]
    if featured:
        out["timing"].update(
            median_feature_ms=float(np.median([m["median_feature_ms"] for m in featured])),
            slowest_feature_ms=float(max(m["max_feature_ms"] for m in featured)))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command")
    fit = commands.add_parser("train")
    fit.add_argument("packed", type=Path)
    fit.add_argument("--output", type=Path, required=True)
    fit.add_argument("--budget", type=float, default=0.05)
    fit.add_argument("--features", type=Path, help="policy_features.npz, for the combined detector")
    report = commands.add_parser("report")
    report.add_argument("folder", type=Path)
    compare = commands.add_parser("compare")
    compare.add_argument("folder", type=Path)
    compare.add_argument("model", type=Path, help="readings model to replay")
    compare.add_argument("--time-limit", type=int, help="also compare a time limit at this step")
    args = parser.parse_args(argv)
    if args.command == "train":
        train(args.packed, args.output, args.budget, args.features)
    elif args.command in ("report", "compare"):
        labels = [json.loads(p.read_text()) for p in sorted(args.folder.glob("*.json"))
                  if p.name != "settings.json"]
        groups = [("live", labels)]
        if args.command == "compare":
            other = replay_folder(args.folder, load_model(args.model))
            groups.append(("readings only, same runs", other))
        for title, found in groups:
            print("== " + title)
            for name, values in summarise(found).items():
                print(name, "  ".join("{}={}".format(k, v) for k, v in values.items()))
        if args.command == "compare":
            print("live warns sooner by {:.1f} steps on failed runs (95% by task {:.1f} to {:.1f})".format(
                *paired(labels, other)))
            if args.time_limit:
                limit = time_limit(labels, args.time_limit)
                print("== time limit at step {}".format(args.time_limit))
                for name, values in summarise(limit).items():
                    if name != "timing":
                        print(name, "  ".join("{}={}".format(k, v) for k, v in values.items()))
                for title, found in (("combined", labels), ("readings only", other)):
                    print("{} warns sooner than the time limit by {:.1f} steps (95% by task {:.1f} to {:.1f})".format(
                        title, *paired(found, limit)))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

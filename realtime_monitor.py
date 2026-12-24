"""Replay saved "continue" runs step by step and raise an alarm before they fail.

At each check the monitor sees only the task, the time, joint and gripper
positions and past actions. An alarm needs the risk to stay above a threshold
for several checks in a row. The threshold is chosen on training starting
positions so that only a set share of successful runs is interrupted.
Joint and gripper positions are read from the saved simulator state; a real
robot reports the same quantities.
"""

import argparse
import json
from pathlib import Path
import time

import numpy as np

import failure_predictor as fp

EVERY = 5            # steps between checks: one per policy query
FIRST = 30           # earliest check, so there is some history
DEADLINE = 330
IN_A_ROW = 3
BUDGETS = (0.05, 0.10, 0.20)
PENALTY = 10.0


def features_at(states, actions, t, task):
    """Inputs at step t: states[:t+1] and actions[:t] only."""
    joints = states[:t + 1, 1:10]
    past = actions[:t]
    width = np.abs(joints[:, 7] - joints[:, 8])
    return np.concatenate([
        np.eye(10)[task], [t / DEADLINE, (t / DEADLINE) ** 2], joints[-1], [width[-1]],
        joints[-1] - joints[-11], joints[-1] - joints[-21],
        past[-10:].mean(0), past[-10:].std(0), past[-30:].mean(0),
        [width[-30:].min(), width[-30:].max()]])


def load(folders):
    runs = []
    for folder in folders:
        report = json.loads((folder / "report.json").read_text())
        for case in report["cases"]:
            if "branches" not in case:
                continue
            directory = folder / "task_{:02d}_init_{:03d}".format(case["task_id"], case["init_state_id"])
            with np.load(directory / "trunk.npz") as trunk, np.load(directory / "continue.npz") as rest:
                states = np.vstack([trunk["states"], rest["states"][1:]])
                actions = np.vstack([trunk["actions"], rest["actions"]])
            times = np.arange(FIRST, len(actions), EVERY)
            x = np.stack([features_at(states, actions, t, case["task_id"]) for t in times])
            runs.append({"set": folder.name, "task": case["task_id"], "init": case["init_state_id"],
                         "failed": not case["branches"]["continue"]["success"],
                         "times": times, "x": x})
    return runs


def alarm_score(risk, in_a_row):
    """Running score: the highest level the risk has held for `in_a_row` checks."""
    score = np.full(len(risk), -np.inf)
    for i in range(in_a_row - 1, len(risk)):
        score[i] = risk[i - in_a_row + 1:i + 1].min()
    return score


def threshold_for(scores, failed, budget):
    """Lowest threshold that interrupts at most `budget` of the successful runs."""
    peaks = np.sort([s.max() for s, bad in zip(scores, failed) if not bad])[::-1]
    allowed = int(budget * len(peaks))
    return np.nextafter(peaks[allowed], np.inf) if allowed < len(peaks) else -np.inf


def first_alarm(score, times, threshold):
    hits = np.flatnonzero(score >= threshold)
    return int(times[hits[0]]) if len(hits) else None


def fit(runs):
    x = np.vstack([r["x"] for r in runs])
    y = np.concatenate([np.full(len(r["times"]), float(r["failed"])) for r in runs])
    return fp.fit_logistic(x, y, PENALTY)


def crossfit_alarms(runs, kind):
    """First alarm step for every run and budget, decided without its starting position."""
    groups = np.array([r["init"] for r in runs])
    folds = fp.group_folds(groups)
    alarms = {budget: [None] * len(runs) for budget in BUDGETS}
    for fold in range(folds.max() + 1):
        train = [runs[i] for i in np.flatnonzero(folds != fold)]
        test = np.flatnonzero(folds == fold)
        if kind == "timeout":                      # risk is just the time
            train_risk = [r["times"].astype(float) for r in train]
            test_risk = [runs[i]["times"].astype(float) for i in test]
            in_a_row = 1
        elif kind == "timeout per task":           # time against that task's usual success time
            usual = {task: np.quantile([r["times"][-1] for r in train
                                        if r["task"] == task and not r["failed"]] or [DEADLINE], 0.9)
                     for task in range(10)}
            train_risk = [r["times"] / usual[r["task"]] for r in train]
            test_risk = [runs[i]["times"] / usual[runs[i]["task"]] for i in test]
            in_a_row = 1
        else:
            inner = fp.group_folds([r["init"] for r in train])
            train_risk = [None] * len(train)
            for k in range(inner.max() + 1):
                model = fit([r for r, f in zip(train, inner) if f != k])
                for j in np.flatnonzero(inner == k):
                    train_risk[j] = model(train[j]["x"])
            model = fit(train)
            test_risk = [model(runs[i]["x"]) for i in test]
            in_a_row = IN_A_ROW
        train_scores = [alarm_score(r, in_a_row) for r in train_risk]
        for budget in BUDGETS:
            cut = threshold_for(train_scores, [r["failed"] for r in train], budget)
            for i, risk in zip(test, test_risk):
                alarms[budget][i] = first_alarm(alarm_score(risk, in_a_row), runs[i]["times"], cut)
    return alarms


def score(runs, alarms):
    failed = [a for r, a in zip(runs, alarms) if r["failed"]]
    fine = [a for r, a in zip(runs, alarms) if not r["failed"]]
    caught = [a for a in failed if a is not None]
    return {"failures": len(failed), "caught": len(caught),
            "caught_by_150": sum(a <= 150 for a in caught),
            "caught_by_200": sum(a <= 200 for a in caught),
            "successes": len(fine), "interrupted": sum(a is not None for a in fine),
            "median_alarm_step": float(np.median(caught)) if caught else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runs = load(args.folders)
    result = {"runs": len(runs), "monitors": {}}
    for kind in ("timeout", "timeout per task", "robot readings"):
        for budget, alarms in crossfit_alarms(runs, kind).items():
            entry = score(runs, alarms)
            for name in sorted({r["set"] for r in runs}):
                keep = [i for i, r in enumerate(runs) if r["set"] == name]
                entry[name] = score([runs[i] for i in keep], [alarms[i] for i in keep])
            result["monitors"]["{} | budget {}".format(kind, budget)] = entry
            print("{:18s} budget {:>4.0%}: caught {}/{} (by step 150: {}, by 200: {}), "
                  "interrupted {}/{}, median alarm step {}".format(
                      kind, budget, entry["caught"], entry["failures"], entry["caught_by_150"],
                      entry["caught_by_200"], entry["interrupted"], entry["successes"],
                      entry["median_alarm_step"]), flush=True)
    model, sample = fit(runs), runs[0]["x"][-1:]
    started = time.perf_counter()
    for _ in range(1000):
        model(sample)
    result["milliseconds_per_prediction"] = time.perf_counter() - started  # 1000 calls
    print("one prediction: {:.3f} ms (features not included)".format(result["milliseconds_per_prediction"]))
    args.output.write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

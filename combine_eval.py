#!/usr/bin/env python3
"""Does adding the policy's internal features help the logistic readings detector?

Same splits, alarm rule and 5% budget as detect_eval. Features are reduced to a
few principal components found on training runs only. "chosen" picks, for each
split, the input set with the earliest warnings on training runs.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

import detect_eval as de
import realtime_monitor as rm
import safe_eval

BUDGET = 0.05
FIT_ROWS = 4000
INPUTS = {"logistic readings": (True, 0), "readings+policy 32": (True, 32),
          "readings+policy 128": (True, 128), "policy 32 only": (False, 32)}
CHOICES = ("logistic readings", "readings+policy 32", "readings+policy 128")


def policy_basis(runs, train, components):
    """Mean and principal components of the policy features of the training runs."""
    rows = np.concatenate([runs[i]["policy"].reshape(len(runs[i]["policy"]), -1) for i in train])
    rows = rows[np.linspace(0, len(rows) - 1, min(FIT_ROWS, len(rows))).astype(int)]
    torch.manual_seed(0)
    sample = torch.from_numpy(rows.astype(np.float32))
    mean = sample.mean(0)
    basis = torch.pca_lowrank(sample - mean, q=min(components, *sample.shape), center=False, niter=4)[2]
    return mean, basis


def add_policy(runs, train, components, keep_readings=True):
    """Copy of runs with principal components of the policy features as inputs."""
    mean, basis = policy_basis(runs, train, components)
    out = []
    for run in runs:
        flat = torch.from_numpy(run["policy"].reshape(len(run["policy"]), -1).astype(np.float32))
        projected = ((flat - mean) @ basis).numpy()
        out.append(dict(run, x=np.hstack([run["x"], projected]) if keep_readings else projected))
    return out


def delay(alarms, runs):
    """Mean alarm step over failed runs, a miss counting as the deadline."""
    values = [rm.DEADLINE if a is None else a for a, r in zip(alarms, runs) if r["failed"]]
    return float(np.mean(values)) if values else float(rm.DEADLINE)


def evaluate(runs, output):
    cases = [{k: r[k] for k in ("task", "init", "fault", "failed")} for r in runs]
    found, picked = {}, []
    for number, (group, train, test) in enumerate(de.splits(runs)):
        failed = [runs[i]["failed"] for i in train]
        options = {}
        for name, (keep, components) in INPUTS.items():
            used = add_policy(runs, train, components, keep) if components else runs
            on_train, on_test = de.risks("logistic readings", used, train, test)
            scores = [rm.alarm_score(r, rm.IN_A_ROW) for r in on_train]
            cut = rm.threshold_for(scores, failed, BUDGET)
            training = [rm.first_alarm(s, runs[i]["times"], cut) for i, s in zip(train, scores)]
            alarms = {int(i): rm.first_alarm(rm.alarm_score(r, rm.IN_A_ROW), runs[i]["times"], cut)
                      for i, r in zip(test, on_test)}
            options[name] = (delay(training, [runs[i] for i in train]), alarms)
        choice = min(CHOICES, key=lambda k: options[k][0])
        picked.append({"group": group, "choice": choice})
        named = {name: value[1] for name, value in options.items()}
        named["chosen"] = options[choice][1]
        for model, alarms in named.items():
            found.setdefault((group, model, BUDGET), {}).update(alarms)
        result = {}
        for key, alarms in found.items():
            mine = [runs[i] for i in alarms]
            result["{} | {} | {}".format(*key)] = dict(rm.score(mine, list(alarms.values())),
                                                       delay=delay(list(alarms.values()), mine))
        output.with_suffix(".alarms.json").write_text(json.dumps(
            {"runs": cases, "alarms": {"{} | {} | {}".format(*k): v for k, v in found.items()}}))
        output.write_text(json.dumps({"splits_done": number + 1, "chosen": picked, "results": result}, indent=1))
        print("split {}/25 ({}) done, chose {}".format(number + 1, group, choice), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packed", type=Path)
    parser.add_argument("features", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runs = safe_eval.load(args.packed, args.features)
    for key, s in evaluate(runs, args.output).items():
        print("{:40s} caught {}/{} interrupted {}/{} median {} delay {:.1f}".format(
            key, s["caught"], s["failures"], s["interrupted"], s["successes"],
            s["median_alarm_step"], s["delay"]))
    print("COMBINE DONE")


if __name__ == "__main__":
    main()

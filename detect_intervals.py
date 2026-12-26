"""Uncertainty ranges for each detector against the plain timeout, on the same runs.

Reads the .alarms.json written by detect_eval.py. Runs sharing a task and starting
position are resampled together; --by task resamples whole tasks (wider ranges).
The ranges cover which cases were tested, not retraining or threshold choice.
"""

import argparse
import json
from pathlib import Path

import numpy as np

METRICS = ("steps earlier", "failures caught", "good runs interrupted")


def measure(failed, alarm):
    """(median alarm step of caught failures, share caught, share of good runs interrupted)."""
    caught = alarm[failed & ~np.isnan(alarm)]
    return np.array([np.median(caught) if len(caught) else np.nan,
                     len(caught) / max(failed.sum(), 1),
                     (~np.isnan(alarm[~failed])).sum() / max((~failed).sum(), 1)])


def difference(failed, model, timeout):
    change = measure(failed, model) - measure(failed, timeout)
    change[0] = -change[0]   # positive means the model alarms earlier
    return change


def interval(failed, model, timeout, groups, samples=2000, seed=0):
    """Point estimate and 95% range of the paired difference, resampling whole groups."""
    members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(samples):
        rows = np.concatenate([members[i] for i in rng.integers(len(members), size=len(members))])
        draws.append(difference(failed[rows], model[rows], timeout[rows]))
    low, high = np.nanpercentile(draws, (2.5, 97.5), axis=0)
    return difference(failed, model, timeout), low, high


def compare(data, budget=0.05, by="start", samples=2000):
    runs, alarms = data["runs"], data["alarms"]
    out = {}
    for key, found in alarms.items():
        group, model, share = key.split(" | ")
        if float(share) != budget or model == "timeout":
            continue
        base = alarms["{} | timeout | {}".format(group, share)]
        index = sorted(found, key=int)
        cases = [runs[int(i)] for i in index]
        failed = np.array([c["failed"] for c in cases])
        mine = np.array([found[i] for i in index], dtype=float)   # no alarm becomes nan
        theirs = np.array([base[i] for i in index], dtype=float)
        groups = np.array([c["task"] if by == "task" else c["task"] * 1000 + c["init"] for c in cases])
        point, low, high = interval(failed, mine, theirs, groups, samples)
        tasks = np.array([c["task"] for c in cases])
        gains = [difference(failed[tasks == t], mine[tasks == t], theirs[tasks == t])[0]
                 for t in np.unique(tasks)]
        out[group, model] = {name: (float(point[k]), float(low[k]), float(high[k]))
                             for k, name in enumerate(METRICS)}
        out[group, model]["tasks earlier"] = (sum(g > 0 for g in gains), sum(not np.isnan(g) for g in gains))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("alarms", type=Path)
    parser.add_argument("--budget", type=float, default=0.05)
    parser.add_argument("--by", choices=("start", "task"), default="start")
    args = parser.parse_args()
    found = compare(json.loads(args.alarms.read_text()), args.budget, args.by)
    for (group, model), s in found.items():
        print("{:11s} {:25s} earlier {:6.1f} [{:6.1f},{:6.1f}]  caught {:+.1%} [{:+.1%},{:+.1%}]  "
              "interrupted {:+.1%} [{:+.1%},{:+.1%}]  tasks {}/{}".format(
                  group, model, *s["steps earlier"], *s["failures caught"],
                  *s["good runs interrupted"], *s["tasks earlier"]))


if __name__ == "__main__":
    main()

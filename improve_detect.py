#!/usr/bin/env python3
"""Three changes to the logistic readings detector, tested on detect_eval's splits.

  backup   warn if the detector or a time limit fires, sharing one false-alarm budget
  in a row how many warnings in a row are needed (1, 2 or 3)
  clues    command against response: gripper command with width, commanded with actual motion

Time since the gripper first closed is deliberately not an input: the injected
faults are timed from that moment. "chosen" picks one combination per split
from training runs only. Every combination is also reported, for information.
"""

import argparse
import json
from pathlib import Path

import numpy as np

import detect_eval as de
import realtime_monitor as rm

BUDGET = 0.05
IN_A_ROW = (1, 2, 3)
BACKUP = (0.0, 0.01, 0.02, 0.03, 0.04)     # part of the budget given to the time limit
BASELINE = ("readings", 3, 0.0)


def clues(pos, gripper, actions, t, gain):
    """Extra inputs at step t, from values up to t and commands before t."""
    width = np.abs(gripper[:t + 1, 0] - gripper[:t + 1, 1])
    closing = (actions[:t, 6] > 0).astype(float)
    held = closing[-10:] * width[t - 9:t + 1]
    out = [closing[-1], closing[-10:].mean(), held.mean(), held.max(),
           np.mean(closing[-10:] * (width[t - 9:t + 1] < 0.002)),
           np.count_nonzero(np.diff(closing)) / 10]
    for window in (10, 20):
        told = gain * actions[t - window:t, :3].sum(0)
        went = pos[t] - pos[t - window]
        out += [np.linalg.norm(told - went), np.linalg.norm(told), np.linalg.norm(went)]
    return np.array(out, dtype=float)


def motion_gain(raw, runs):
    """Metres moved per unit of command, fitted on the given runs."""
    told = np.vstack([raw[i][2][t - 10:t, :3].sum(0) for i in runs for t in raw[i][3]])
    went = np.vstack([raw[i][0][t] - raw[i][0][t - 10] for i in runs for t in raw[i][3]])
    return float((told * went).sum() / (told * told).sum())


def combined_alarm(score, times, cut, limit):
    """First check where the detector or the time limit fires."""
    hits = np.flatnonzero((score >= cut) | (times >= limit))
    return int(times[hits[0]]) if len(hits) else None


def cuts(scores, runs, share):
    """Time limit using `share` of the budget, then the lowest detector threshold
    keeping the two together within BUDGET of the successful runs."""
    fine = [(s, r["times"]) for s, r in zip(scores, runs) if not r["failed"]]
    limit = np.inf
    if share:
        limit = rm.threshold_for([r["times"].astype(float) for r in runs],
                                 [r["failed"] for r in runs], share)
    taken = sum(bool((times >= limit).any()) for _, times in fine)
    # Peaks of the detector among good runs the time limit leaves alone.
    peaks = np.sort([s[times < limit].max(initial=-np.inf) for s, times in fine
                     if not (times >= limit).any()])[::-1]
    allowed = max(int(BUDGET * len(fine)) - taken, 0)
    cut = np.nextafter(peaks[allowed], np.inf) if allowed < len(peaks) else -np.inf
    return cut, limit


def delay(alarms, runs, deadline=rm.DEADLINE):
    """Mean alarm step over failed runs, a miss counting as the deadline. Lower is better."""
    values = [deadline if a is None else a for a, r in zip(alarms, runs) if r["failed"]]
    return float(np.mean(values)) if values else float(deadline)


def evaluate(runs, raw, output):
    found, picked = {}, []
    for number, (group, train, test) in enumerate(de.splits(runs)):
        gain = motion_gain(raw, train)
        sets = {"readings": runs,
                "readings+clues": [dict(r, x=np.hstack([r["x"], np.stack(
                    [clues(raw[i][0], raw[i][1], raw[i][2], t, gain) for t in raw[i][3]])]))
                    for i, r in enumerate(runs)]}
        options = {}
        for name, used in sets.items():
            on_train, on_test = de.risks("logistic readings", used, train, test)
            train_runs = [runs[i] for i in train]
            for need in IN_A_ROW:
                scores = [rm.alarm_score(r, need) for r in on_train]
                for share in BACKUP:
                    cut, limit = cuts(scores, train_runs, share)
                    on_training = [combined_alarm(s, r["times"], cut, limit)
                                   for s, r in zip(scores, train_runs)]
                    alarms = {int(i): combined_alarm(rm.alarm_score(risk, need), runs[i]["times"], cut, limit)
                              for i, risk in zip(test, on_test)}
                    options[(name, need, share)] = (delay(on_training, train_runs), alarms)
        choice = min(options, key=lambda k: (options[k][0], k))
        picked.append({"group": group, "choice": list(choice)})
        named = {"{}, {} in a row, backup {:.0%}".format(*key): value[1] for key, value in options.items()}
        named.update({"baseline": options[BASELINE][1], "chosen": options[choice][1]})
        times = {int(i): runs[i]["times"].astype(float) for i in test}
        cut = rm.threshold_for([runs[i]["times"].astype(float) for i in train],
                               [runs[i]["failed"] for i in train], BUDGET)
        named["timeout"] = {i: rm.first_alarm(t, runs[i]["times"], cut) for i, t in times.items()}
        for model, alarms in named.items():
            found.setdefault((group, model, BUDGET), {}).update(alarms)
        result = {}
        for key, alarms in found.items():
            mine = [runs[i] for i in alarms]
            result["{} | {} | {}".format(*key)] = dict(rm.score(mine, list(alarms.values())),
                                                       delay=delay(list(alarms.values()), mine))
        cases = [{k: r[k] for k in ("task", "init", "fault", "failed")} for r in runs]
        output.with_suffix(".alarms.json").write_text(json.dumps(
            {"runs": cases, "alarms": {"{} | {} | {}".format(*k): v for k, v in found.items()}}))
        output.write_text(json.dumps({"splits_done": number + 1, "chosen": picked, "results": result}, indent=1))
        print("split {} ({}) chose {}".format(number + 1, group, choice), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packed", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runs, _ = de.load(args.packed)
    with np.load(args.packed) as data:
        z = {k: data[k] for k in ("step_offsets", "robot0_eef_pos", "robot0_gripper_qpos",
                                  "requested_action")}
    raw = []
    for i, run in enumerate(runs):
        s = slice(z["step_offsets"][i], z["step_offsets"][i + 1])
        raw.append((z["robot0_eef_pos"][s], z["robot0_gripper_qpos"][s], z["requested_action"][s], run["times"]))
    for key, s in evaluate(runs, raw, args.output).items():
        if key.split(" | ")[1] in ("timeout", "baseline", "chosen"):
            print("{:34s} caught {}/{} interrupted {}/{} median {} delay {:.1f}".format(
                key, s["caught"], s["failures"], s["interrupted"], s["successes"],
                s["median_alarm_step"], s["delay"]))


if __name__ == "__main__":
    main()

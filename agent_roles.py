#!/usr/bin/env python3
"""What does a vision-language agent add to the fast detector? Rules: AGENT_TEST.md.

  ask    (server) replay the detector on saved runs and ask the agent about each one
  score  (anywhere) choose agreement levels on development runs, report on the others

`ask` is safe to run again: finished runs are skipped.
"""

import argparse
import json
import math
import os
from pathlib import Path
import time

import numpy as np
from PIL import Image

import agent_pilot as ap
import live_detect as ld

EVERY, FIRST_ASK = 30, 60
LEVELS = range(0, 101, 5)


def run_name(label):
    return "{}_task_{:02d}_init_{:03d}".format(label["fault"], label["task_id"], label["init_state_id"])


def ask_runs(folder, detector, output, ask):
    output.mkdir(parents=True, exist_ok=True)
    for label in ld.replay_folder(folder, detector):
        name = run_name(label)
        if (output / (name + ".json")).exists():
            continue
        alarm = label["monitor"]["alarm_step"]
        steps = set(range(FIRST_ASK, label["end_step"], EVERY)) | ({alarm} if alarm is not None else set())
        with np.load(str(folder / (name + ".npz"))) as data:
            saved = {key: data[key] for key in ("query_step", "query_image", "query_wrist_image")}
        answers = []
        for step in sorted(steps):
            shown = ap.frames(saved, step)
            if shown is None:
                continue
            images = [Image.fromarray(np.asarray(x, dtype=np.uint8)) for x in shown]
            prompt = ap.PROMPT.format(instruction=label["instruction"], seconds=step / ld.CONTROL_HZ)
            started = time.time()
            text = ask(images, prompt)
            parsed = ap.parse(text)
            answers.append({"step": step, "chance": None if parsed is None else parsed["failure_chance"],
                            "seconds": time.time() - started, "raw": text})
        result = {"success": label["success"], "task_id": label["task_id"], "fault": label["fault"],
                  "detector_step": alarm, "answers": answers}
        temporary = output / (name + ".json.partial")
        temporary.write_text(json.dumps(result, indent=1))
        os.replace(str(temporary), str(output / (name + ".json")))
        print("asked {} {} times".format(name, len(answers)), flush=True)


def agent_alarm(run, level, start=0):
    """When the first agreeing answer at or after `start` would actually arrive."""
    arrivals = [a["step"] + math.ceil(a["seconds"] * ld.CONTROL_HZ) for a in run["answers"]
                if a["step"] >= start and a["chance"] is not None and a["chance"] >= level]
    return min((s for s in arrivals if s < ld.DEADLINE), default=None)


def checked(run, level):
    """The detector's alarm, kept only when the agent agrees then or later."""
    alarm = run["detector_step"]
    if alarm is None:
        return None
    then = [a for a in run["answers"] if a["step"] == alarm]
    if not then or then[0]["chance"] is None:          # no readable opinion: keep the alarm
        return alarm
    return agent_alarm(run, level, alarm)


def first(*steps):
    return min((s for s in steps if s is not None), default=None)


def alarms(runs, role, check_level, monitor_level):
    if role == "detector":
        return [r["detector_step"] for r in runs]
    if role == "checker":
        return [checked(r, check_level) for r in runs]
    if role == "monitor":
        return [first(r["detector_step"], agent_alarm(r, monitor_level)) for r in runs]
    return [first(checked(r, check_level), agent_alarm(r, monitor_level)) for r in runs]


def counts(runs, found):
    failed = [s for r, s in zip(runs, found) if not r["success"]]
    fine = [s for r, s in zip(runs, found) if r["success"]]
    return {"failures": len(failed), "caught": sum(s is not None for s in failed),
            "good_runs": len(fine), "interrupted": sum(s is not None for s in fine),
            # A missed failure is only noticed at the time limit.
            "mean_warning_step": float(np.mean([ld.DEADLINE if s is None else s for s in failed]))
            if failed else None}


def choose(runs):
    """Agreement levels from development runs, as written in AGENT_TEST.md."""
    base = counts(runs, alarms(runs, "detector", 0, 0))
    allowed = []
    for level in LEVELS:
        row = counts(runs, alarms(runs, "checker", level, 0))
        if row["caught"] >= base["caught"] - 1:
            # Ties: lose fewer failures, then ask the least of the agent.
            allowed.append((row["interrupted"], -row["caught"], level))
    check_level = min(allowed)[2]
    monitor_level = next((level for level in LEVELS
                          if counts(runs, alarms(runs, "monitor", 0, level))["interrupted"]
                          <= base["interrupted"] + 1), 101)
    return check_level, monitor_level


def read(folder):
    return [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))]


def report(development, test):
    check_level, monitor_level = choose(development)
    lines = ["levels from development: checker {} monitor {}".format(check_level, monitor_level)]
    for role in ("detector", "checker", "monitor", "both"):
        row = counts(test, alarms(test, role, check_level, monitor_level))
        lines.append("RESULT {:8s} caught {}/{}  interrupted {}/{}  mean warning step {:.1f}".format(
            role, row["caught"], row["failures"], row["interrupted"], row["good_runs"],
            row["mean_warning_step"]))
    seconds = [a["seconds"] for r in test for a in r["answers"]]
    unreadable = sum(a["chance"] is None for r in test for a in r["answers"])
    lines.append("RESULT agent seconds per answer: median {:.1f}, worst {:.1f}; unreadable {}/{}".format(
        np.median(seconds), max(seconds), unreadable, len(seconds)))
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    asking = commands.add_parser("ask")
    asking.add_argument("folders", type=Path, nargs="+", help="saved run folders")
    asking.add_argument("--detector", type=Path, required=True)
    asking.add_argument("--output", type=Path, required=True)
    asking.add_argument("--model", default=ap.MODEL)
    scoring = commands.add_parser("score")
    scoring.add_argument("development", type=Path)
    scoring.add_argument("test", type=Path)
    args = parser.parse_args(argv)
    if args.command == "ask":
        ask = ap.load_model(args.model)
        for folder in args.folders:
            ask_runs(folder, ld.load_model(args.detector), args.output / folder.name, ask)
    else:
        print("\n".join(report(read(args.development), read(args.test))))


if __name__ == "__main__":
    main()

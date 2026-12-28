#!/usr/bin/env python3
"""Rerun a few failed retries from the recovery pilot and save a video of each.

Left half: carry on. Right half: go back to the start and retry. Both halves are the
same until the alarm. For looking at why retries fail; it adds no new results.
Requires serve_seeded_policy.py. Simulation only.
"""

import argparse
import json
from pathlib import Path

import collect_detection as det
import recover_on_alarm as rec

# The first two failed retries of each fault in the pilot's log: (fault, task, start).
CASES = (("nudge", 0, 28), ("nudge", 4, 28), ("drop", 8, 28), ("drop", 4, 29),
         ("goal", 1, 28), ("goal", 2, 28))
BEFORE_REPEAT = 5      # before the alarm we keep one frame per policy query (every 5 steps)


def side_by_side(before, carry_on, retry, np):
    """One video: the shared start, then both responses next to each other."""
    def pair(left, right):
        gap = np.full((left.shape[0], 4, 3), 255, dtype=left.dtype)
        return np.concatenate((left, gap, right), axis=1)

    frames = [pair(f, f) for f in before for _ in range(BEFORE_REPEAT)]
    for i in range(max(len(carry_on), len(retry))):
        frames.append(pair(carry_on[min(i, len(carry_on) - 1)], retry[min(i, len(retry) - 1)]))
    return frames


def record_case(argv, video, main, write, np):
    """Run main(argv) while keeping the camera frames, then write the video."""
    before, branches = [], {}
    check, segment = rec.live_detect.Monitor.check, rec.branch.run_segment

    def watching_check(self, step, history, observation, *args, **kwargs):
        before.append(np.ascontiguousarray(observation["agentview_image"][::-1, ::-1]).copy())
        return check(self, step, history, observation, *args, **kwargs)

    def keeping_segment(*args, **kwargs):
        result = segment(*args, **kwargs)
        if "arm" in kwargs:            # a response after the alarm, not the run up to it
            last = np.ascontiguousarray(result[4]["agentview_image"][::-1, ::-1])
            branches[kwargs["arm"]] = list(result[3]) + [last]
        return result

    rec.live_detect.Monitor.check, rec.branch.run_segment = watching_check, keeping_segment
    try:
        main(argv)
    finally:
        rec.live_detect.Monitor.check, rec.branch.run_segment = check, segment
    if "continue" not in branches or "home" not in branches:
        return False
    write(str(video), side_by_side(before, branches["continue"], branches["home"], np), fps=20)
    return True


def compare(new, old):
    """Did the rerun reproduce the pilot?"""
    if new.get("alarm_step") != old.get("alarm_step"):
        return "DIFFERS (alarm {} then, {} now)".format(old.get("alarm_step"), new.get("alarm_step"))
    for name in ("continue", "retry"):
        a, b = old["responses"][name], new["responses"][name]
        if (a["success_480"], a["end_step"]) != (b["success_480"], b["end_step"]):
            return "DIFFERS ({} ended at {} then, {} now)".format(name, a["end_step"], b["end_step"])
    return "same as the pilot"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pilot", type=Path, required=True, help="output folder of recover_on_alarm.py")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--monitor", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18765)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    import imageio
    import numpy as np

    args.output.mkdir(parents=True, exist_ok=True)
    for fault, task, init in CASES:
        name = det.case_name(fault, task, init)
        video = args.output / (name + ".mp4")
        if video.exists():
            continue
        saved = args.output / "cases" / (name + ".json")
        if saved.exists():             # rerun needed: the video is missing
            saved.unlink()
        made = record_case(["--faults", fault, "--tasks", str(task), "--inits", str(init),
                            "--monitor", str(args.monitor), "--port", str(args.port),
                            "--output", str(args.output / "cases")],
                           video, rec.main, imageio.mimwrite, np)
        check = compare(json.loads(saved.read_text()), json.loads((args.pilot / (name + ".json")).read_text()))
        print("VIDEO {} {}: {}".format(name, "saved" if made else "not made (no alarm)", check), flush=True)


if __name__ == "__main__":
    main()

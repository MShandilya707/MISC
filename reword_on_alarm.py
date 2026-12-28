#!/usr/bin/env python3
"""At the alarm, retry with the original instruction and with one updated to the scene.

The updated wording uses the simulator's true object positions, so this is an upper
bound. Rules are in INSTRUCTION_TEST.md. Same arguments as recover_on_alarm.py.
"""

import json
from pathlib import Path

import recover_on_alarm as rec

RESPONSES = (("continue", "continue"), ("retry", "home"), ("reworded", "home"))
LANDMARKS = {"plate_1": "plate", "glazed_rim_porcelain_ramekin_1": "ramekin", "cookies_1": "cookie box"}
MOVED_SIDEWAYS, MOVED_UP, NEAR, MARGIN = 0.05, 0.03, 0.20, 0.05
DISTURBED = 0.05          # another object moved further than this counts as harm


def updated_instruction(original, start, now, other, landmarks, np):
    """Positions are xyz; `landmarks` maps a spoken name to its position."""
    def apart(a, b):
        return float(np.linalg.norm(np.asarray(a)[:2] - np.asarray(b)[:2]))

    if apart(start, now) <= MOVED_SIDEWAYS and abs(now[2] - start[2]) <= MOVED_UP:
        return original
    choices = [(apart(other, where) - apart(now, where), name) for name, where in landmarks.items()
               if apart(now, where) <= NEAR and apart(other, where) - apart(now, where) >= MARGIN]
    if not choices:
        return original
    return "pick up the black bowl next to the {} and place it on the plate".format(max(choices)[1])


def positions(env, np):
    """(target bowl, other bowl, {landmark name: position}) from the simulator."""
    core = env.env
    goals = core.parsed_problem["goal_state"]
    target = goals[0][1]
    others = [n for n in core.objects_dict if "bowl" in n and n != target]
    if len(goals) != 1 or "bowl" not in target or len(others) != 1:
        raise RuntimeError("Expected one goal and two bowls, got {} and {}".format(goals, others))

    def where(name):
        return np.array(core.sim.data.body_xpos[core.obj_body_id[name]], copy=True)

    missing = [n for n in LANDMARKS if n not in core.obj_body_id and n != "cookies_1"]
    if missing:
        raise RuntimeError("Landmarks not found: {}".format(missing))
    return (where(target), where(others[0]),
            {spoken: where(n) for n, spoken in LANDMARKS.items() if n in core.obj_body_id})


def make_queries(env, instruction, query, np):
    """Called once per run, after the scene has settled and before anything is disturbed."""
    start = positions(env, np)[0]
    notes, chosen = {}, []

    def reworded(step, observation):
        if not chosen:                       # first query after returning to the start pose
            now, other, landmarks = positions(env, np)
            chosen.append(updated_instruction(instruction, start, now, other, landmarks, np))
            notes.update(reworded_instruction=chosen[0], changed=chosen[0] != instruction)
        return query(step, observation, chosen[0])

    return {"reworded": reworded}, notes


def make_objects(env, np):
    """Positions of every movable object except the one the task asks to move."""
    core = env.env
    target = core.parsed_problem["goal_state"][0][1]

    def objects():
        return {n: np.array(core.sim.data.body_xpos[core.obj_body_id[n]], copy=True)
                for n in core.objects_dict if n != target}

    return objects


def disturbed(response):
    return any(d > DISTURBED for d in response.get("moved_m", {}).values())


def summarise(cases):
    """Successes of each response on alarmed runs, split by whether the words changed."""
    alarmed = [c for c in cases if c["alarm_step"] is not None]
    out = {}
    for label, want in (("changed", True), ("unchanged", False)):
        mine = [c for c in alarmed if c.get("changed", False) is want]
        row = {"runs": len(mine)}
        for name, _ in RESPONSES:
            row[name + "_330"] = sum(c["responses"][name]["success"] for c in mine)
            row[name + "_480"] = sum(c["responses"][name]["success_480"] for c in mine)
            row[name + "_disturbed"] = sum(disturbed(c["responses"][name]) for c in mine)
            row[name + "_clean_330"] = sum(c["responses"][name]["success"]
                                           and not disturbed(c["responses"][name]) for c in mine)
        out[label] = row
    out["total"] = {"runs": len(cases), "alarmed": len(alarmed)}
    return out


def main(argv=None):
    rec.main(argv, responses=RESPONSES, make_queries=make_queries, report=summarise,
             sources=(Path(__file__),), make_objects=make_objects)


if __name__ == "__main__":
    main()

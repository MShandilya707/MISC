#!/usr/bin/env python3
"""Pilot: can a vision-language model read what is happening in saved runs?

For a small mix of failed and successful runs, show the model only the frames up
to a chosen step and ask simple questions. The true outcome and fault are used to
pick runs and to score answers; they are never put in the prompt. Each question
saves the frames it showed, so answers can be checked by eye.
"""

import argparse
import json
from pathlib import Path
import random
import re
import time

import numpy as np
from PIL import Image

MODEL = "Qwen/Qwen3.8-27B"
FAULTS = ("nudge", "drop", "goal")
STEPS = (100, 160)
EARLIER = 20   # steps between the two recent overview frames

PROMPT = """A robot arm is doing this task: "{instruction}".
You see, in order:
1. the overhead camera at the start,
2. the overhead camera a moment ago,
3. the overhead camera now,
4. the wrist camera now.
{seconds:.0f} seconds have passed. A normal attempt takes about 6 to 8 seconds.

Reply with only this JSON:
{{"stage": "reaching" | "grasping" | "carrying" | "placing" | "finished",
 "holding_object": true or false,
 "object_missed_or_dropped": true or false,
 "target_place_moved": true or false,
 "failure_chance": a number from 0 to 100,
 "reason": "one short sentence"}}"""


def pick_runs(folder, per_group=3, unchanged=2, seed=0):
    """Failed and successful runs for every fault, plus a few unchanged ones."""
    labels = {p.stem: json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))
              if p.name != "settings.json"}
    rng, chosen = random.Random(seed), []
    for fault in FAULTS:
        for success in (False, True):
            names = [n for n, x in labels.items() if x["fault"] == fault and x["success"] == success
                     and x["analysis_only"]["fault_step"] is not None and x["end_step"] > STEPS[0]]
            chosen += rng.sample(names, min(per_group, len(names)))
    names = [n for n, x in labels.items() if x["fault"] == "none" and x["end_step"] > STEPS[0]]
    chosen += rng.sample(names, min(unchanged, len(names)))
    return [(n, labels[n]) for n in chosen]


def frames(saved, step):
    """The four frames available at `step`, or None if the run had ended."""
    steps = saved["query_step"]
    if step > steps[-1]:
        return None
    now = int(np.searchsorted(steps, step, side="right")) - 1
    earlier = max(int(np.searchsorted(steps, steps[now] - EARLIER, side="right")) - 1, 0)
    return [saved["query_image"][0], saved["query_image"][earlier],
            saved["query_image"][now], saved["query_wrist_image"][now]]


def parse(text):
    """The JSON object in the reply, or None."""
    found = re.search(r"\{.*\}", text, re.S)
    if not found:
        return None
    try:
        answer = json.loads(found.group(0))
        answer["failure_chance"] = float(answer["failure_chance"])
    except (ValueError, KeyError, TypeError):
        return None
    return answer


def run(folder, output, ask, per_group=3, steps=STEPS):
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for name, label in pick_runs(folder, per_group):
        with np.load(str(folder / (name + ".npz"))) as data:
            saved = {key: data[key] for key in ("query_step", "query_image", "query_wrist_image")}
        for step in steps:
            shown = frames(saved, step)
            if shown is None:
                continue
            images = [Image.fromarray(np.asarray(x, dtype=np.uint8)) for x in shown]
            sheet = Image.new("RGB", (sum(i.width for i in images), images[0].height))
            for k, image in enumerate(images):
                sheet.paste(image, (k * images[0].width, 0))
            sheet.save(str(output / "{}_step_{:03d}.png".format(name, step)))
            prompt = PROMPT.format(instruction=label["instruction"], seconds=step / 20)
            started = time.time()
            text = ask(images, prompt)
            fault_step = label["analysis_only"]["fault_step"]
            results.append({"run": name, "step": step, "answer": parse(text), "raw": text,
                            "seconds": time.time() - started,
                            "truth": {"failed": not label["success"], "fault": label["fault"],
                                      "fault_happened": fault_step is not None and fault_step <= step}})
            (output / "answers.json").write_text(json.dumps(results, indent=1))
            print("{} step {}: {}".format(name, step, results[-1]["answer"] or "UNREADABLE"), flush=True)
    return results


def summary(results):
    """One line per step: how failure chance separates failed from successful runs."""
    lines = []
    for step in sorted({r["step"] for r in results}):
        mine = [r for r in results if r["step"] == step and r["answer"]]
        bad = [r["answer"]["failure_chance"] for r in mine if r["truth"]["failed"]]
        good = [r["answer"]["failure_chance"] for r in mine if not r["truth"]["failed"]]
        ranking = (np.mean([(b > g) + 0.5 * (b == g) for b in bad for g in good])
                   if bad and good else float("nan"))
        moved = [r for r in mine if r["truth"]["fault"] == "goal" and r["truth"]["fault_happened"]]
        lines.append("SUMMARY step={} failed={} ok={} mean_chance_failed={:.0f} mean_chance_ok={:.0f} "
                     "ranking={:.2f} saw_target_move={}/{} unreadable={}".format(
                         step, len(bad), len(good), np.mean(bad) if bad else float("nan"),
                         np.mean(good) if good else float("nan"), ranking,
                         sum(r["answer"].get("target_place_moved") is True for r in moved), len(moved),
                         sum(r["step"] == step and not r["answer"] for r in results)))
    if results:
        lines.append("SUMMARY seconds_per_question={:.1f}".format(np.median([r["seconds"] for r in results])))
    return lines


def load_model(name):
    import torch
    from transformers import AutoModelForMultimodalLM, AutoProcessor

    processor = AutoProcessor.from_pretrained(name)
    model = AutoModelForMultimodalLM.from_pretrained(name, device_map="cuda", dtype=torch.bfloat16)

    def ask(images, prompt):
        content = [{"type": "image", "image": image} for image in images]
        content.append({"type": "text", "text": prompt})
        inputs = processor.apply_chat_template(
            [{"role": "user", "content": content}], add_generation_prompt=True, tokenize=True,
            return_dict=True, return_tensors="pt", enable_thinking=False).to(model.device)
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=200, do_sample=False)
        return processor.decode(out[0][inputs["input_ids"].shape[-1]:], skip_special_tokens=True)

    return ask


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--per-group", type=int, default=3)
    args = parser.parse_args()
    if not (args.folder / "settings.json").exists():
        parser.error("{} is not a collection folder".format(args.folder))
    for line in summary(run(args.folder, args.output, load_model(args.model), args.per_group)):
        print(line, flush=True)


if __name__ == "__main__":
    main()

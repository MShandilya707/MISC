#!/usr/bin/env python3
"""Paper figures from the saved development runs. Run from the project folder.

fig1  risk over one failing run, scored by a model that never saw its initial state
fig2  share of runs alarmed by each step, on initial states unseen in training
"""

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_eval as de
import failure_predictor as fp
import realtime_monitor as rm

BLUE, ORANGE, AQUA, GREY, INK, MUTED = "#257de0", "#f47230", "#00b894", "#8a8a8a", "#191919", "#666666"
OUT = Path("paper/figures")
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": INK, "text.color": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": "#e8e8e8",
                     "grid.linewidth": 0.6, "legend.frameon": False, "savefig.dpi": 300})


def save(figure, name):
    for suffix in ("png", "pdf"):
        figure.savefig(OUT / "{}.{}".format(name, suffix), bbox_inches="tight")
    plt.close(figure)


def example():
    """The first failed, disturbed run whose alarm step is the median one."""
    runs, _ = de.load("runs/detect_packed.npz")
    with np.load("runs/detect_packed.npz") as data:
        labels = [json.loads(str(t)) for t in data["labels"]]
    fold = fp.group_folds([r["init"] for r in runs])
    found = []
    for k in range(5):
        train, test = np.flatnonzero(fold != k), np.flatnonzero(fold == k)
        on_train, on_test = de.risks("logistic readings", runs, train, test)
        cut = rm.threshold_for([rm.alarm_score(r, rm.IN_A_ROW) for r in on_train],
                               [runs[i]["failed"] for i in train], 0.05)
        for i, risk in zip(test, on_test):
            alarm = rm.first_alarm(rm.alarm_score(risk, rm.IN_A_ROW), runs[i]["times"], cut)
            if runs[i]["failed"] and alarm is not None:
                found.append((int(i), alarm, cut, risk))
    median = np.median([f[1] for f in found])
    i, alarm, cut, risk = min((f for f in found if labels[f[0]]["fault"] != "none"),
                              key=lambda f: (abs(f[1] - median), f[0]))
    return runs[i]["times"], risk, cut, alarm, labels[i]


def figure1():
    times, risk, cut, alarm, label = example()
    fault = label["analysis_only"]["fault_step"]
    figure, axis = plt.subplots(figsize=(6.4, 2.7))
    axis.plot(times, risk, color=BLUE, lw=2)
    axis.axhline(cut, color=GREY, lw=1, ls="--")
    axis.text(327, cut - 0.03, "alarm threshold", color=MUTED, ha="right", va="top")
    for x, text, style in ((fault, "disturbance\n(hidden from detector)", ":"), (240, "time limit", "--")):
        axis.axvline(x, color=GREY, lw=1, ls=style)
        axis.text(x + 3, 0.1, text, color=MUTED, va="center")
    axis.plot([alarm], [risk[list(times).index(alarm)]], "o", ms=8, color=BLUE, mec="white", mew=2)
    axis.annotate("alarm, step {}".format(alarm), (alarm, risk[list(times).index(alarm)]),
                  xytext=(-8, 6), textcoords="offset points", ha="right", color=INK)
    axis.set(xlim=(0, 330), ylim=(0, 1.05), xlabel="control step (20 per second)",
             ylabel="estimated risk of failure")
    save(figure, "fig1_one_failure")
    print("fig1:", label["instruction"], "| fault", label["fault"], "at", fault, "| alarm", alarm,
          "| threshold {:.3f}".format(cut))


def figure2():
    ours = json.loads(Path("runs/detect_eval_v2.alarms.json").read_text())
    safe = json.loads(Path("runs/safe_eval.alarms.json").read_text())
    assert ours["runs"] == safe["runs"]
    lines = (("Ours (readings)", ours, "logistic readings", BLUE, "-"),
             ("SAFE-style MLP", safe, "safe mlp", ORANGE, "-"),
             ("SAFE-style LSTM", safe, "safe lstm", AQUA, "-"),
             ("Time limit", ours, "timeout", GREY, "--"))
    steps = np.arange(30, 331, 5)
    figure, axes = plt.subplots(1, 2, figsize=(6.8, 2.8), sharex=True)
    for axis, failed, title, top in ((axes[0], True, "Failed runs detected (%)", 105),
                                     (axes[1], False, "Successful runs interrupted (%)", 10.5)):
        for name, source, model, colour, style in lines:
            alarms = source["alarms"]["starts | {} | 0.05".format(model)]
            mine = [a for i, a in alarms.items() if ours["runs"][int(i)]["failed"] == failed]
            share = [100 * sum(a is not None and a <= t for a in mine) / len(mine) for t in steps]
            axis.step(steps, share, where="post", color=colour, ls=style, lw=2, label=name)
            print("fig2:", title.split()[0], name, "final {:.1f}% of {}".format(share[-1], len(mine)))
        axis.set_title(title, fontsize=9, loc="left")
        axis.set(xlim=(30, 330), ylim=(0, top), xlabel="alarm raised by step")
    figure.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=4,
                  bbox_to_anchor=(0.5, 1.06), fontsize=8)
    figure.tight_layout()
    save(figure, "fig2_detected_over_time")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    figure1()
    figure2()

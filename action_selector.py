"""Predict success for each action and intervene only when the predicted gain is large enough.

Every choice (penalty, margin, fixed arm) is made on training starting positions
only; test positions are used once. The harm limits are applied to training
data and are NOT a guarantee on new data.
"""

import argparse
import json
from pathlib import Path

import numpy as np

import failure_predictor as fp

ARMS = fp.ARMS
HARM_LIMITS = (0.01, 0.02, 0.05, 1.0)


class Features:
    """Plain columns, plus principal components of images found from training rows."""

    def __init__(self, x, images=None):
        self.x = x
        self.gram = None if images is None else images @ images.T

    def build(self, train):
        if self.gram is None:
            return self.x
        columns = self.gram[:, train]
        inner = self.gram[np.ix_(train, train)]
        centred = columns - columns.mean(1, keepdims=True) - inner.mean(0) + inner.mean()
        values, vectors = np.linalg.eigh(centred[train])
        order = np.argsort(values)[::-1][:fp.IMAGE_COMPONENTS]
        order = order[values[order] > 1e-9 * values.max()]
        return np.hstack([self.x, centred @ vectors[:, order] / np.sqrt(values[order])])


def fit_predict(features, y, groups, train, test):
    """Fit on the train rows (penalty by grouped folds inside them), predict the test rows."""
    full = features.build(train)
    x, labels = full[train], y[train]
    if labels.min() == labels.max():
        return np.full(len(test), labels[0])
    inner = fp.group_folds(groups[train])

    def inner_loss(penalty):
        total = 0.0
        for k in range(inner.max() + 1):
            model = fp.fit_logistic(x[inner != k], labels[inner != k], penalty)
            p = np.clip(model(x[inner == k]), 1e-6, 1 - 1e-6)
            total -= np.sum(labels[inner == k] * np.log(p) + (1 - labels[inner == k]) * np.log(1 - p))
        return total

    return fp.fit_logistic(x, labels, min(fp.PENALTIES, key=inner_loss))(full[test])


def predictions(features, success, groups, train, test):
    """Out-of-fold success estimates for train rows, and estimates for test rows."""
    inner = fp.group_folds(groups[train])
    on_train = np.zeros((len(train), len(ARMS)))
    on_test = np.zeros((len(test), len(ARMS)))
    for a in range(len(ARMS)):
        y = success[:, a].astype(float)
        for k in range(inner.max() + 1):
            on_train[inner == k, a] = fit_predict(
                features, y, groups, train[inner != k], train[inner == k])
        on_test[:, a] = fit_predict(features, y, groups, train, test)
    return on_train, on_test


def choose_rule(candidates, success, limit):
    """candidates: (rule, arm per row) pairs. Most successes within the harm limit."""
    keep = success[:, 0]
    best, best_score = None, -1
    for rule, arm in candidates:
        outcome = success[np.arange(len(arm)), arm]
        harm = (keep & ~outcome).sum() / max(1, keep.sum())
        if harm <= limit and (outcome.sum(), -(arm != 0).sum()) > (best_score, -best[1] if best else 0):
            best, best_score = (rule, (arm != 0).sum()), outcome.sum()
    return best[0]


def gain_rule(estimate):
    arm = 1 + estimate[:, 1:].argmax(1)
    gain = estimate[np.arange(len(arm)), arm] - estimate[:, 0]
    return arm, gain


def per_action(train_estimate, test_estimate, success, limit):
    """Take the best-looking recovery when its predicted gain over continue reaches a margin."""
    arm, gain = gain_rule(train_estimate)
    cuts = np.append(np.unique(gain), np.inf)
    cut = choose_rule([(c, np.where(gain >= c, arm, 0)) for c in cuts], success, limit)
    arm, gain = gain_rule(test_estimate)
    return np.where(gain >= cut, arm, 0)


def failure_threshold(train_estimate, test_estimate, success, limit):
    """Baseline: one fixed recovery whenever predicted failure of continue is high."""
    risk = 1 - train_estimate[:, 0]
    cuts = np.append(np.unique(risk), np.inf)
    candidates = [((c, a), np.where(risk >= c, a, 0))
                  for a in range(1, len(ARMS)) for c in cuts]
    cut, arm = choose_rule(candidates, success, limit)
    return np.where(1 - test_estimate[:, 0] >= cut, arm, 0)


POLICIES = {"per action": per_action, "failure threshold": failure_threshold}


def score(chosen, success, mask):
    keep = success[mask, 0]
    outcome = success[mask, chosen[mask]]
    harms = int((keep & ~outcome).sum())
    return {"successes": int(outcome.sum()), "acted": int((chosen[mask] != 0).sum()),
            "rescues": int((outcome & ~keep).sum()), "harms": harms,
            "harm_rate": harms / max(1, int(keep.sum()))}


def interval(difference, groups):
    """95% range of a summed per-case difference, resampling whole starting positions."""
    totals = np.array([difference[groups == g].sum() for g in np.unique(groups)])
    picks = np.random.default_rng(0).integers(0, len(totals), (5000, len(totals)))
    return [float(v) for v in np.percentile(totals[picks].sum(1), [2.5, 97.5])]


def evaluate(rows):
    success = np.array([r["success"] for r in rows], dtype=bool)
    groups = np.array([r["init"] for r in rows])
    folds = fp.group_folds(groups)
    sets = np.array([r["set"] for r in rows])
    task = np.eye(10)[[r["task"] for r in rows]]
    width = np.array([[r["width"]] for r in rows])
    inputs = {"task only": Features(task),
              "width + task": Features(np.hstack([width, task])),
              "robot readings": Features(np.stack([r["x"] for r in rows]))}
    if "image" in rows[0]:
        inputs["images + task"] = Features(task, np.stack([r["image"] for r in rows]))
    everything = np.ones(len(rows), bool)
    result = {"cases": len(rows),
              "fixed": {arm: score(np.full(len(rows), a), success, everything)
                        for a, arm in enumerate(ARMS)},
              "best_per_case": int(success.any(1).sum()), "policies": {}}
    for name, features in inputs.items():
        chosen = {(p, limit): np.zeros(len(rows), int) for p in POLICIES for limit in HARM_LIMITS}
        for fold in range(folds.max() + 1):
            train, test = np.flatnonzero(folds != fold), np.flatnonzero(folds == fold)
            on_train, on_test = predictions(features, success, groups, train, test)
            for (policy, limit), arms in chosen.items():
                arms[test] = POLICIES[policy](on_train, on_test, success[train], limit)
        for (policy, limit), arms in chosen.items():
            entry = score(arms, success, everything)
            outcome = success[np.arange(len(rows)), arms].astype(int)
            entry["gain_over_never_95"] = interval(outcome - success[:, 0], groups)
            for subset in sorted(set(sets)):
                entry[subset] = score(arms, success, sets == subset)
            result["policies"]["{} | {} | limit {}".format(name, policy, limit)] = entry
        print("done " + name, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--images", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(fp.load(args.folders, args.images))
    args.output.write_text(json.dumps(result, indent=2))
    print("cases {}  best per case {}".format(result["cases"], result["best_per_case"]))
    for name, s in result["fixed"].items():
        print("always {:9s} successes {} harms {}".format(name, s["successes"], s["harms"]))
    for name, s in result["policies"].items():
        print("{:52s} successes {} acted {} rescues {} harms {} ({:.1%}) gain95 {}".format(
            name, s["successes"], s["acted"], s["rescues"], s["harms"], s["harm_rate"],
            s["gain_over_never_95"]))


if __name__ == "__main__":
    main()

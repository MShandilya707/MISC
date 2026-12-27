"""First failure predictor and simple baselines on the collected paired cases.

Only information available to the robot at the decision point is used: task id,
arm and gripper readings, actions and the policy's own planned actions.
Simulator state, object poses and fault settings are never read as inputs.
Starting positions are never shared between training and test.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.stats import rankdata

ARMS = ("continue", "hold", "retreat", "home")
FOLDS = 5
PENALTIES = (0.3, 1.0, 3.0, 10.0, 30.0, 100.0)
IMAGE_COMPONENTS = 32


def auroc(labels, scores):
    labels = np.asarray(labels, dtype=bool)
    positives, negatives = labels.sum(), (~labels).sum()
    if not positives or not negatives:
        return float("nan")
    ranks = rankdata(scores)
    return float((ranks[labels].sum() - positives * (positives + 1) / 2) / (positives * negatives))


def group_folds(groups, folds=FOLDS):
    """Fold number per row; every row of one group lands in the same fold."""
    order = {group: i % folds for i, group in enumerate(sorted(set(groups)))}
    return np.array([order[group] for group in groups])


def fit_logistic(x, y, penalty):
    mean, scale = x.mean(0), x.std(0)
    scale[scale < 1e-8] = 1.0
    z = (x - mean) / scale

    def loss(w):
        logits = z @ w[:-1] + w[-1]
        value = np.sum(np.logaddexp(0, logits) - y * logits) + 0.5 * penalty * w[:-1] @ w[:-1]
        error = np.exp(-np.logaddexp(0, -logits)) - y
        return value, np.append(z.T @ error + penalty * w[:-1], error.sum())

    w = minimize(loss, np.zeros(x.shape[1] + 1), jac=True, method="L-BFGS-B").x

    def predict(new):
        return np.exp(-np.logaddexp(0, -(((new - mean) / scale) @ w[:-1] + w[-1])))

    predict.mean, predict.scale, predict.weights = mean, scale, w
    return predict


def project(images, train):
    """Principal components of the image features, found from training rows only."""
    mean = images[train].mean(0)
    _, _, components = np.linalg.svd(images[train] - mean, full_matrices=False)
    return (images - mean) @ components[:IMAGE_COMPONENTS].T


def crossfit(x, y, groups, folds, images=None):
    """Out-of-fold risk for each row, with the penalty chosen inside the training rows."""
    risk = np.zeros(len(y))
    for fold in range(folds.max() + 1):
        train, test = folds != fold, folds == fold
        inner = group_folds(groups[train])
        full = x if images is None else np.hstack([x, project(images, train)])

        def inner_loss(penalty):
            total = 0.0
            for k in range(inner.max() + 1):
                model = fit_logistic(full[train][inner != k], y[train][inner != k], penalty)
                p = np.clip(model(full[train][inner == k]), 1e-6, 1 - 1e-6)
                held = y[train][inner == k]
                total -= np.sum(held * np.log(p) + (1 - held) * np.log(1 - p))
            return total

        model = fit_logistic(full[train], y[train], min(PENALTIES, key=inner_loss))
        risk[test] = model(full[test])
    return risk


def intervene(risk, success, folds, arm):
    """Act when risk exceeds a threshold picked on the other folds; count outcomes."""
    keep, act = success[:, 0], success[:, ARMS.index(arm)]
    chosen = np.zeros(len(risk), dtype=bool)
    for fold in range(folds.max() + 1):
        train, test = folds != fold, folds == fold
        cuts = np.append(np.unique(risk[train]), np.inf)
        cut = max(cuts, key=lambda c: (np.where(risk[train] >= c, act[train], keep[train]).sum(), c))
        chosen[test] = risk[test] >= cut
    outcome = np.where(chosen, act, keep)
    return {"successes": int(outcome.sum()), "acted": int(chosen.sum()),
            "rescues": int((chosen & act & ~keep).sum()), "harms": int((chosen & keep & ~act).sum())}


def features(trunk, task):
    width = np.abs(trunk["robot0_gripper_qpos"][:, 0] - trunk["robot0_gripper_qpos"][:, 1])
    position, quat = trunk["robot0_eef_pos"], trunk["robot0_eef_quat"]
    actions, chunk = trunk["requested_action"], trunk["query_chunk"][-1]

    def ago(values, steps):
        return values[max(0, len(values) - 1 - steps)]

    parts = [np.eye(10)[task], [width[-1]], position[-1], quat[-1],
             chunk.mean(0), chunk[-1]]
    for steps in (5, 10, 20):
        parts += [[width[-1] - ago(width, steps)], position[-1] - ago(position, steps)]
    for window in (10, 30):
        parts += [actions[-window:].mean(0), actions[-window:].std(0),
                  [width[-window:].min(), width[-window:].max()]]
    return np.concatenate([np.asarray(p, dtype=float) for p in parts])


def load(folders, image_file=None):
    images = {}
    if image_file:
        with np.load(image_file, allow_pickle=False) as saved:
            images = dict(zip(saved["names"].tolist(), saved["features"]))
    rows = []
    for folder in folders:
        report = json.loads((folder / "report.json").read_text())
        for case in report["cases"]:
            if "branches" not in case:
                continue
            task, init = case["task_id"], case["init_state_id"]
            name = "task_{:02d}_init_{:03d}".format(task, init)
            with np.load(folder / name / "trunk.npz", allow_pickle=False) as trunk:
                trunk = {key: trunk[key] for key in trunk.files}
            width = trunk["robot0_gripper_qpos"][-1]
            extra = {}
            if image_file:
                extra["image"] = images[folder.name + "/" + name].astype(float).ravel()
            rows.append({**extra, "set": folder.name, "task": task, "init": init,
                         "x": features(trunk, task), "width": float(abs(width[0] - width[1])),
                         "success": [bool(case["branches"][arm]["success"]) for arm in ARMS]})
    return rows


def evaluate(rows):
    x = np.stack([r["x"] for r in rows])
    success = np.array([r["success"] for r in rows])
    failed = (~success[:, 0]).astype(float)
    groups = np.array([r["init"] for r in rows])
    folds = group_folds(groups)
    task = np.eye(10)[[r["task"] for r in rows]]
    width = np.array([[r["width"]] for r in rows])
    sets = np.array([r["set"] for r in rows])
    risks = {
        "task only": crossfit(task, failed, groups, folds),
        "gripper width rule": -width[:, 0],
        "width + task": crossfit(np.hstack([width, task]), failed, groups, folds),
        "robot readings": crossfit(x, failed, groups, folds),
    }
    if "image" in rows[0]:
        images = np.stack([r["image"] for r in rows])
        risks["images + task"] = crossfit(task, failed, groups, folds, images)
        risks["images + readings"] = crossfit(x, failed, groups, folds, images)
    result = {"cases": len(rows), "continue_failures": int(failed.sum()),
              "never_intervene": int(success[:, 0].sum()), "models": {}}
    for name, risk in risks.items():
        entry = {"auroc": auroc(failed, risk)}
        for subset in sorted(set(sets)):
            entry["auroc_" + subset] = auroc(failed[sets == subset], risk[sets == subset])
        for arm in ARMS[1:]:
            entry[arm] = intervene(risk, success, folds, arm)
        result["models"][name] = entry
    # 95% range of each model's gain over width + task, resampling whole starting positions.
    index = {group: np.flatnonzero(groups == group) for group in sorted(set(groups))}
    for name, risk in risks.items():
        if name in ("task only", "gripper width rule", "width + task"):
            continue
        rng = np.random.default_rng(0)
        for label, mask in [("all", np.ones(len(rows), bool))] + [(s, sets == s) for s in sorted(set(sets))]:
            gains = []
            for _ in range(2000):
                pick = np.concatenate([index[g] for g in rng.choice(list(index), len(index))])
                pick = pick[mask[pick]]
                gains.append(auroc(failed[pick], risk[pick])
                             - auroc(failed[pick], risks["width + task"][pick]))
            result["models"][name]["gain_95_" + label] = [
                float(v) for v in np.nanpercentile(gains, [2.5, 97.5])]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--images", type=Path, help="file from extract_image_features.py")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate(load(args.folders, args.images))
    text = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(text)
    print(text)


if __name__ == "__main__":
    main()

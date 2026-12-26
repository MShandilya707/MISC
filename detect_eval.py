"""Failure detectors on the packed runs, tested three ways.

  starts  starting positions never trained on
  fault   one kind of fault never trained on (nudge, drop or goal)
  tasks   two tasks never trained on

Every detector checks once per policy query using only past information. Its
alarm threshold is set on training runs so that a chosen share of successful
runs is interrupted; the share actually interrupted on test runs is reported.
Fault details are used only to build the splits, never as inputs.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

import failure_predictor as fp
import realtime_monitor as rm

FAULTS = ("nudge", "drop", "goal")
COMPONENTS, PCA_ROWS = 32, 4000
HIDDEN, EPOCHS, BATCH = 32, 15, 64
MODELS = ("timeout", "timeout per task", "chunk consistency", "logistic readings",
          "logistic readings+images", "gru readings", "gru readings+images")


def readings(pos, quat, gripper, actions, t, task):
    """Inputs at step t: sensed values up to t and actions before t."""
    width = np.abs(gripper[:t + 1, 0] - gripper[:t + 1, 1])
    past = actions[:t]
    return np.concatenate([
        [t / rm.DEADLINE, (t / rm.DEADLINE) ** 2], pos[t], quat[t], gripper[t], [width[t]],
        pos[t] - pos[t - 10], pos[t] - pos[t - 20], [width[t] - width[t - 10], width[t] - width[t - 20]],
        past[-10:].mean(0), past[-10:].std(0), past[-30:].mean(0),
        [width[-30:].min(), width[-30:].max()], np.eye(10)[task]])


def disagreement(chunks, executed=5):
    """Running total of how much each new plan differs from the previous one where they overlap."""
    total, out = 0.0, np.zeros(len(chunks))
    for q in range(1, len(chunks)):
        old, new = chunks[q - 1][executed:], chunks[q][:len(chunks[q - 1]) - executed]
        total += float(np.linalg.norm(old - new, axis=1).mean())
        out[q] = total
    return out


def load(path):
    with np.load(path) as data:
        z = {key: data[key] for key in data.files}
    runs, rows = [], []
    for i, text in enumerate(z["labels"]):
        label = json.loads(str(text))
        s = slice(z["step_offsets"][i], z["step_offsets"][i + 1])
        first, last = z["query_offsets"][i], z["query_offsets"][i + 1]
        steps, task = z["query_step"][first:last], label["task_id"]
        keep = np.flatnonzero(steps >= rm.FIRST)
        x = np.stack([readings(z["robot0_eef_pos"][s], z["robot0_eef_quat"][s],
                               z["robot0_gripper_qpos"][s], z["requested_action"][s], t, task)
                      for t in steps[keep]])
        runs.append({"task": task, "init": label["init_state_id"], "fault": label["fault"],
                     "failed": not label["success"], "times": steps[keep], "x": x,
                     "chunk": disagreement(z["query_chunk"][first:last])[keep],
                     "rows": slice(len(rows), len(rows) + len(keep))})
        rows.extend(first + keep)
    features = z["features"].reshape(len(z["features"]), -1)[np.array(rows)]
    return runs, torch.from_numpy(features)


def add_images(runs, features, train):
    """Copy of runs with image principal components (from training rows only) appended to x."""
    rows = np.concatenate([np.arange(runs[i]["rows"].start, runs[i]["rows"].stop) for i in train])
    rows = rows[np.linspace(0, len(rows) - 1, min(PCA_ROWS, len(rows))).astype(int)]
    torch.manual_seed(0)
    sample = features[torch.from_numpy(rows)].float()
    mean = sample.mean(0)
    components = torch.pca_lowrank(sample - mean, q=COMPONENTS, center=False, niter=4)[2]
    projected = np.vstack([((part.float() - mean) @ components).numpy()
                           for part in features.split(4096)])
    return [dict(r, x=np.hstack([r["x"], projected[r["rows"]]])) for r in runs]


def fit_logistic(runs):
    model = rm.fit(runs)
    return lambda run: model(run["x"])


class Net(torch.nn.Module):
    def __init__(self, width):
        super().__init__()
        self.gru = torch.nn.GRU(width, HIDDEN, batch_first=True)   # one direction: past only
        self.out = torch.nn.Linear(HIDDEN, 1)

    def forward(self, x):
        return self.out(self.gru(x)[0])[..., 0]


def fit_gru(runs, seed=0):
    torch.manual_seed(seed)
    stacked = np.vstack([r["x"] for r in runs])
    mean, scale = stacked.mean(0), stacked.std(0)
    scale[scale < 1e-6] = 1.0

    def tensor(run):
        return torch.tensor(np.clip((run["x"] - mean) / scale, -10, 10), dtype=torch.float32)

    sequences = [tensor(r) for r in runs]
    lengths = torch.tensor([len(s) for s in sequences])
    x = torch.nn.utils.rnn.pad_sequence(sequences, batch_first=True)
    y = torch.tensor([float(r["failed"]) for r in runs])[:, None].expand(x.shape[:2])
    mask = (torch.arange(x.shape[1])[None] < lengths[:, None]).float()
    net = Net(x.shape[2])
    optimiser = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=1e-2)
    for _ in range(EPOCHS):
        for batch in torch.randperm(len(runs)).split(BATCH):
            longest = int(lengths[batch].max())
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                net(x[batch, :longest]), y[batch, :longest], reduction="none")
            optimiser.zero_grad()
            ((loss * mask[batch, :longest]).sum() / mask[batch, :longest].sum()).backward()
            optimiser.step()
    net.eval()

    def risk(run):
        with torch.no_grad():
            return torch.sigmoid(net(tensor(run)[None]))[0].numpy().astype(float)

    return risk


def risks(model, runs, train, test):
    """Risk traces for training runs (never scored by a model that saw them) and test runs."""
    if model == "timeout":
        return ([runs[i]["times"].astype(float) for i in train],
                [runs[i]["times"].astype(float) for i in test])
    if model == "chunk consistency":
        return [runs[i]["chunk"] for i in train], [runs[i]["chunk"] for i in test]
    if model == "timeout per task":
        every = [runs[i]["times"][-1] for i in train if not runs[i]["failed"]]
        usual = {}
        for task in range(10):
            mine = [runs[i]["times"][-1] for i in train
                    if runs[i]["task"] == task and not runs[i]["failed"]]
            usual[task] = np.quantile(mine or every, 0.9)   # unseen task: all tasks together
        return ([runs[i]["times"] / usual[runs[i]["task"]] for i in train],
                [runs[i]["times"] / usual[runs[i]["task"]] for i in test])
    fit = fit_gru if model.startswith("gru") else fit_logistic
    inner = fp.group_folds([runs[i]["init"] for i in train], 3)
    on_train = [None] * len(train)
    for k in range(3):
        score = fit([runs[i] for i, f in zip(train, inner) if f != k])
        for j in np.flatnonzero(inner == k):
            on_train[j] = score(runs[train[j]])
    score = fit([runs[i] for i in train])
    return on_train, [score(runs[i]) for i in test]


def splits(runs):
    """(name of result group, train indices, test indices)."""
    fold = fp.group_folds([r["init"] for r in runs])
    for k in range(5):
        yield "starts", np.flatnonzero(fold != k), np.flatnonzero(fold == k)
    for fault in FAULTS:
        kind = np.array([r["fault"] for r in runs])
        for k in range(5):
            yield ("fault " + fault, np.flatnonzero((fold != k) & (kind != fault)),
                   np.flatnonzero((fold == k) & np.isin(kind, (fault, "none"))))
    task = np.array([r["task"] for r in runs])
    for k in range(5):
        held = np.isin(task, (2 * k, 2 * k + 1))
        yield "tasks", np.flatnonzero(~held), np.flatnonzero(held)


def evaluate(runs, features, output, models=MODELS):
    found = {}   # (group, model, budget) -> {run index: alarm step or None}
    cases = [{k: r[k] for k in ("task", "init", "fault", "failed")} for r in runs]
    for number, (group, train, test) in enumerate(splits(runs)):
        with_images = None
        for model in models:
            if model.endswith("+images") and with_images is None:
                with_images = add_images(runs, features, train)
            used = with_images if model.endswith("+images") else runs
            on_train, on_test = risks(model, used, train, test)
            in_a_row = 1 if model.startswith(("timeout", "chunk")) else rm.IN_A_ROW
            scores = [rm.alarm_score(r, in_a_row) for r in on_train]
            for budget in rm.BUDGETS:
                cut = rm.threshold_for(scores, [runs[i]["failed"] for i in train], budget)
                for i, risk in zip(test, on_test):
                    alarm = rm.first_alarm(rm.alarm_score(risk, in_a_row), runs[i]["times"], cut)
                    found.setdefault((group, model, budget), {})[int(i)] = alarm
        result = {"{} | {} | {}".format(*key): rm.score([runs[i] for i in v], list(v.values()))
                  for key, v in found.items()}
        alarms = {"{} | {} | {}".format(*key): v for key, v in found.items()}
        output.with_suffix(".alarms.json").write_text(json.dumps({"runs": cases, "alarms": alarms}))
        output.write_text(json.dumps({"splits_done": number + 1, "results": result}, indent=1))
        print("split {} ({}) done".format(number + 1, group), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packed", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", nargs="+", choices=MODELS, default=list(MODELS))
    args = parser.parse_args()
    torch.set_num_threads(4)
    runs, features = load(args.packed)
    print("{} runs, {} failures, {} checks".format(
        len(runs), sum(r["failed"] for r in runs), len(features)), flush=True)
    for key, s in evaluate(runs, features, args.output, args.models).items():
        print("{:52s} caught {}/{} interrupted {}/{} by150 {} median {}".format(
            key, s["caught"], s["failures"], s["interrupted"], s["successes"],
            s["caught_by_150"], s["median_alarm_step"]))


if __name__ == "__main__":
    main()

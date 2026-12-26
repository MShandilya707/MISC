"""SAFE-style detectors on the policy's internal features, tested our three ways.

Follows SAFE (Gu et al., arXiv 2506.09937) where its description allows:
  safe mlp   a two-layer network per step; the score is the running sum
  safe lstm  a one-layer LSTM; the score is its output at each step
Both learn from one success or failure label per run, and alarm against a
threshold that changes with time, shaped on successful training runs.

Differences from SAFE, to be stated in the paper: the threshold is set by our
interruption budget, not by conformal prediction; the feature choice and weight
penalty are picked on training starting positions; 300 epochs.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

import detect_eval as de
import failure_predictor as fp
import realtime_monitor as rm

HIDDEN, EPOCHS, BATCH, RATE = 256, 300, 512, 3e-4
VARIANTS = ("first flow, first action", "first flow, last action",
            "last flow, first action", "last flow, last action")
PENALTIES = (1e-3, 1e-2, 1e-1)
MODELS = ("safe mlp", "safe lstm")


class Mlp(torch.nn.Module):
    def __init__(self, width):
        super().__init__()
        self.body = torch.nn.Sequential(torch.nn.Linear(width, HIDDEN), torch.nn.ReLU(),
                                        torch.nn.Linear(HIDDEN, 1))

    def forward(self, x):
        return torch.sigmoid(self.body(x)[..., 0]).cumsum(1)


class Lstm(torch.nn.Module):
    def __init__(self, width):
        super().__init__()
        self.lstm = torch.nn.LSTM(width, HIDDEN, batch_first=True)   # one direction: past only
        self.out = torch.nn.Linear(HIDDEN, 1)

    def forward(self, x):
        return torch.sigmoid(self.out(self.lstm(x)[0])[..., 0])


def fit(kind, sequences, failed, penalty, device, epochs=EPOCHS, seed=0):
    """sequences: list of (steps, width) tensors. Returns score(sequences)."""
    torch.manual_seed(seed)
    x = torch.nn.utils.rnn.pad_sequence(sequences, batch_first=True).to(device)
    lengths = torch.tensor([len(s) for s in sequences], device=device)
    mask = (torch.arange(x.shape[1], device=device)[None] < lengths[:, None]).float()
    mean = (x * mask[..., None]).sum((0, 1)) / mask.sum()
    scale = (((x - mean) * mask[..., None]).pow(2).sum() / (mask.sum() * x.shape[2])).sqrt().clamp_min(1e-6)
    x = (x - mean) / scale
    y = torch.tensor(failed, dtype=torch.float32, device=device)
    # Failed and successful runs count equally in total.
    weight = torch.where(y > 0, 0.5 / y.sum().clamp_min(1), 0.5 / (1 - y).sum().clamp_min(1))
    net = (Mlp if kind == "safe mlp" else Lstm)(x.shape[2]).to(device)
    optimiser = torch.optim.Adam(net.parameters(), lr=RATE)
    steps = torch.arange(1, x.shape[1] + 1, device=device, dtype=torch.float32)[None]
    for _ in range(epochs):
        for batch in torch.randperm(len(sequences), device=device).split(BATCH):
            s, m, label = net(x[batch]), mask[batch], y[batch][:, None]
            if kind == "safe mlp":   # push the running sum up for failures, down otherwise
                loss = label * (steps - s) + (1 - label) * s
            else:
                loss = torch.nn.functional.binary_cross_entropy(s, label.expand_as(s), reduction="none")
            per_run = (loss * m).sum(1) / m.sum(1)
            total = (per_run * weight[batch]).sum() / weight[batch].sum()
            total = total + penalty * sum(p.pow(2).sum() for n, p in net.named_parameters() if "weight" in n)
            optimiser.zero_grad()
            total.backward()
            optimiser.step()
    net.eval()

    def score(others):
        with torch.no_grad():
            return [net((s.to(device)[None] - mean) / scale)[0].cpu().numpy().astype(float)
                    for s in others]

    return score


def auc(scores, failed):
    """Chance that a failed run scores above a successful one at the same check.

    Only runs still going at that check are compared. Failed runs always last
    longest, so comparing whole runs would reward a score for merely growing.
    """
    failed = np.asarray(failed, bool)
    total = pairs = 0.0
    for k in range(max(len(s) for s in scores)):
        alive = np.array([len(s) > k for s in scores])
        bad = np.array([s[k] for s, keep in zip(scores, alive & failed) if keep])
        good = np.array([s[k] for s, keep in zip(scores, alive & ~failed) if keep])
        if len(bad) and len(good):
            total += float((bad[:, None] > good[None]).sum() + 0.5 * (bad[:, None] == good[None]).sum())
            pairs += len(bad) * len(good)
    return total / pairs if pairs else 0.5


def band(successful):
    """Mean and spread of successful runs at each check; finished runs hold their last score."""
    longest = max(len(s) for s in successful)
    table = np.stack([np.pad(s, (0, longest - len(s)), mode="edge") for s in successful])
    mean, spread = table.mean(0), table.std(0)
    return mean, np.maximum(spread, max(1e-3, 0.1 * float(spread.mean())))


def against_band(score, mean, spread):
    at = np.minimum(np.arange(len(score)), len(mean) - 1)
    return (score - mean[at]) / spread[at]


def risks(kind, runs, train, test, device, variants=VARIANTS, penalties=PENALTIES, epochs=EPOCHS):
    """Band-relative scores for training runs (cross-fitted) and test runs."""
    inner = fp.group_folds([runs[i]["init"] for i in train], 3)
    failed = [runs[i]["failed"] for i in train]

    def sequences(indices, v):
        return [torch.from_numpy(runs[i]["policy"][:, v].astype(np.float32)) for i in indices]

    best = None
    for v in range(len(variants)):
        x = sequences(train, v)
        for penalty in penalties:
            on_train = [None] * len(train)
            for k in range(3):
                keep = np.flatnonzero(inner != k)
                model = fit(kind, [x[j] for j in keep], [failed[j] for j in keep], penalty, device, epochs)
                held = np.flatnonzero(inner == k)
                for j, s in zip(held, model([x[j] for j in held])):
                    on_train[j] = s
            quality = auc(on_train, failed)
            if best is None or quality > best[0]:
                best = (quality, v, penalty, on_train)
    quality, v, penalty, on_train = best
    model = fit(kind, sequences(train, v), failed, penalty, device, epochs)
    on_test = model(sequences(test, v))
    mean, spread = band([s for s, bad in zip(on_train, failed) if not bad])
    print("    {} chose {}, penalty {}, training AUC {:.3f}".format(kind, variants[v], penalty, quality),
          flush=True)
    return ([against_band(s, mean, spread) for s in on_train],
            [against_band(s, mean, spread) for s in on_test])


def load(packed, features):
    runs, _ = de.load(packed)
    with np.load(packed) as z:
        names, offsets, steps = z["names"], z["query_offsets"], z["query_step"]
    with np.load(features) as f:
        if not (np.array_equal(f["names"], names) and np.array_equal(f["query_offsets"], offsets)):
            raise RuntimeError("The features file and the packed runs do not line up")
        policy = f["features"]
    for i, run in enumerate(runs):
        first, last = offsets[i], offsets[i + 1]
        run["policy"] = policy[first:last][steps[first:last] >= rm.FIRST]
    return runs


def evaluate(runs, output, device, models=MODELS, **settings):
    cases = [{k: r[k] for k in ("task", "init", "fault", "failed")} for r in runs]
    found, done = {}, 0
    if output.exists():   # resume after a stopped job
        done = json.loads(output.read_text())["splits_done"]
        saved = json.loads(output.with_suffix(".alarms.json").read_text())
        if saved["runs"] != cases:
            raise RuntimeError("{} was made from other runs; use a new --output".format(output))
        found = {tuple(k.split(" | ")): {int(i): a for i, a in v.items()} for k, v in saved["alarms"].items()}
        found = {(g, m, float(b)): v for (g, m, b), v in found.items()}
    result = {}
    for number, (group, train, test) in enumerate(de.splits(runs)):
        if number >= done:
            for model in ("timeout",) + tuple(models):
                if model == "timeout":
                    on_train, on_test = de.risks(model, runs, train, test)
                else:
                    on_train, on_test = risks(model, runs, train, test, device, **settings)
                failed = [runs[i]["failed"] for i in train]
                for budget in rm.BUDGETS:
                    cut = rm.threshold_for(on_train, failed, budget)
                    for i, score in zip(test, on_test):
                        alarm = rm.first_alarm(score, runs[i]["times"], cut)
                        found.setdefault((group, model, budget), {})[int(i)] = alarm
        result = {"{} | {} | {}".format(*key): rm.score([runs[i] for i in v], list(v.values()))
                  for key, v in found.items()}
        if number >= done:
            alarms = {"{} | {} | {}".format(*key): v for key, v in found.items()}
            output.with_suffix(".alarms.json").write_text(json.dumps({"runs": cases, "alarms": alarms}))
            output.write_text(json.dumps({"splits_done": number + 1, "results": result}, indent=1))
            print("split {} ({}) done".format(number + 1, group), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packed", type=Path)
    parser.add_argument("features", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", nargs="+", choices=MODELS, default=list(MODELS))
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    runs = load(args.packed, args.features)
    print("{} runs, {} failures, training on {}".format(
        len(runs), sum(r["failed"] for r in runs), device), flush=True)
    for key, s in evaluate(runs, args.output, device, args.models).items():
        print("{:40s} caught {}/{} interrupted {}/{} by150 {} median {}".format(
            key, s["caught"], s["failures"], s["interrupted"], s["successes"],
            s["caught_by_150"], s["median_alarm_step"]))


if __name__ == "__main__":
    main()

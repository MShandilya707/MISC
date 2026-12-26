"""Same step-by-step protocol as realtime_monitor.py, with a small GRU instead.

The GRU sees the same readings as the logistic monitor at each check, and keeps
its own memory of earlier checks. Settings are fixed in advance, not tuned.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

import failure_predictor as fp
import realtime_monitor as rm

HIDDEN, EPOCHS, BATCH = 32, 30, 32


class Net(torch.nn.Module):
    def __init__(self, width):
        super().__init__()
        self.gru = torch.nn.GRU(width, HIDDEN, batch_first=True)   # one direction: past only
        self.out = torch.nn.Linear(HIDDEN, 1)

    def forward(self, x):
        return self.out(self.gru(x)[0])[..., 0]


def fit(runs, seed):
    torch.manual_seed(seed)
    stacked = np.vstack([r["x"] for r in runs])
    mean, scale = stacked.mean(0), stacked.std(0)
    scale[scale < 1e-8] = 1.0
    sequences = [torch.tensor((r["x"] - mean) / scale, dtype=torch.float32) for r in runs]
    lengths = torch.tensor([len(s) for s in sequences])
    x = torch.nn.utils.rnn.pad_sequence(sequences, batch_first=True)
    y = torch.tensor([float(r["failed"]) for r in runs])[:, None].expand(x.shape[:2])
    mask = (torch.arange(x.shape[1])[None] < lengths[:, None]).float()
    net = Net(x.shape[2])
    optimiser = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=1e-2)
    for _ in range(EPOCHS):
        for batch in torch.randperm(len(runs)).split(BATCH):
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                net(x[batch]), y[batch], reduction="none")
            optimiser.zero_grad()
            ((loss * mask[batch]).sum() / mask[batch].sum()).backward()
            optimiser.step()
    net.eval()

    def risk(run):
        with torch.no_grad():
            z = torch.tensor((run["x"] - mean) / scale, dtype=torch.float32)
            return torch.sigmoid(net(z[None]))[0].numpy().astype(float)

    return risk


def alarms_for(runs, seed):
    folds = fp.group_folds([r["init"] for r in runs])
    alarms = {budget: [None] * len(runs) for budget in rm.BUDGETS}
    for fold in range(folds.max() + 1):
        train = [runs[i] for i in np.flatnonzero(folds != fold)]
        test = np.flatnonzero(folds == fold)
        inner = fp.group_folds([r["init"] for r in train])
        train_risk = [None] * len(train)
        for k in range(inner.max() + 1):
            model = fit([r for r, f in zip(train, inner) if f != k], seed)
            for j in np.flatnonzero(inner == k):
                train_risk[j] = model(train[j])
        model = fit(train, seed)
        train_scores = [rm.alarm_score(r, rm.IN_A_ROW) for r in train_risk]
        for budget in rm.BUDGETS:
            cut = rm.threshold_for(train_scores, [r["failed"] for r in train], budget)
            for i in test:
                score = rm.alarm_score(model(runs[i]), rm.IN_A_ROW)
                alarms[budget][i] = rm.first_alarm(score, runs[i]["times"], cut)
        print("seed {} fold {} done".format(seed, fold), flush=True)
    return alarms


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runs = rm.load(args.folders)
    result = {}
    for seed in (0, 1, 2):
        for budget, alarms in alarms_for(runs, seed).items():
            entry = rm.score(runs, alarms)
            result["seed {} | budget {}".format(seed, budget)] = entry
            print("GRU seed {} budget {:.0%}: {}".format(seed, budget, entry), flush=True)
    args.output.write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

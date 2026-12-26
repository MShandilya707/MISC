#!/usr/bin/env python3
"""Pack collected detection runs into one file, with pi05 image features.

Run on the server with ~/misc/openpi/.venv/bin/python, with the policy server
stopped. Every policy query of every run is encoded (both cameras, pooled to
2 x 2). Rows of all runs are stacked; *_offsets say where each run starts.
"""

import argparse
import json
from pathlib import Path

import numpy as np

import extract_image_features as ex

GRID = 2
STEP_KEYS = ("robot0_eef_pos", "robot0_eef_quat", "robot0_gripper_qpos", "requested_action")
QUERY_KEYS = ("query_step", "query_chunk")


def encode_run(data, encode, batch):
    """(queries, 2 cameras, GRID, GRID, width) features for one run."""
    images = np.concatenate([data["query_image"], data["query_wrist_image"]])
    pooled = np.concatenate([ex.pool(np.asarray(encode(images[i:i + batch])), GRID)
                             for i in range(0, len(images), batch)])
    count = len(images) // 2
    return np.stack([pooled[:count], pooled[count:]], axis=1)


def pack(folder, encode, batch=64):
    labels = [p for p in sorted(folder.glob("*.json")) if p.name != "settings.json"]
    if not labels:
        raise RuntimeError("No finished runs in {}".format(folder))
    names, text, features = [], [], []
    columns = {key: [] for key in STEP_KEYS + QUERY_KEYS}
    steps, queries = [0], [0]
    for number, path in enumerate(labels, 1):
        with np.load(path.with_suffix(".npz"), allow_pickle=False) as data:
            for key in columns:
                columns[key].append(data[key])
            features.append(encode_run(data, encode, batch))
            steps.append(steps[-1] + len(data["requested_action"]))
            queries.append(queries[-1] + len(data["query_step"]))
        names.append(path.stem)
        text.append(path.read_text())
        if number % 50 == 0 or number == len(labels):
            print("packed {}/{} runs".format(number, len(labels)), flush=True)
    result = {key: np.concatenate(value) for key, value in columns.items()}
    result.update(names=np.array(names), labels=np.array(text), features=np.concatenate(features),
                  step_offsets=np.array(steps), query_offsets=np.array(queries))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path,
                        default=Path.home() / "misc/cache/openpi/openpi-assets/checkpoints/pi05_libero")
    args = parser.parse_args()
    result = pack(args.folder, ex.policy_encoder(args.checkpoint))
    np.savez(args.output, **result)
    print("Saved {} runs, features {} to {}".format(
        len(result["names"]), result["features"].shape, args.output), flush=True)


if __name__ == "__main__":
    main()

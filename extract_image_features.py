#!/usr/bin/env python3
"""Encode saved decision-point images with the frozen pi05 image encoder.

Run on the server with ~/misc/openpi/.venv/bin/python, with the policy server
stopped. No simulator is used. For each case it encodes both cameras at the
last policy query before the decision point and at the query 20 steps earlier.
"""

import argparse
import json
from pathlib import Path

import numpy as np

QUERIES_BACK = (4, 0)  # five steps between queries
CAMERAS = ("query_image", "query_wrist_image")
GRID = 4


def pool(tokens, size=GRID):
    """Average a square patch grid (batch, side*side, width) down to size x size."""
    batch, count, width = tokens.shape
    side = int(round(count ** 0.5))
    if side * side != count or side % size:
        raise ValueError("Unexpected token count {}".format(count))
    block = side // size
    grid = tokens.reshape(batch, size, block, size, block, width)
    return grid.mean(axis=(2, 4)).astype(np.float16)


def case_images(folders):
    for folder in folders:
        report = json.loads((folder / "report.json").read_text())
        for case in report["cases"]:
            if "branches" not in case:
                continue
            name = "task_{:02d}_init_{:03d}".format(case["task_id"], case["init_state_id"])
            with np.load(folder / name / "trunk.npz", allow_pickle=False) as trunk:
                last = len(trunk["query_step"]) - 1
                images = np.stack([trunk[camera][max(0, last - back)]
                                   for back in QUERIES_BACK for camera in CAMERAS])
            yield "{}/{}".format(folder.name, name), images


def extract(folders, encode, batch=16):
    """encode maps uint8 images (n, 224, 224, 3) to patch tokens (n, tokens, width)."""
    names, features, pending = [], [], []

    def flush():
        images = np.concatenate(pending)
        pooled = pool(np.asarray(encode(images)))
        features.append(pooled.reshape((len(pending), -1) + pooled.shape[1:]))
        pending.clear()
        print("encoded {} cases".format(len(names)), flush=True)

    for name, images in case_images(folders):
        names.append(name)
        pending.append(images)
        if len(pending) == batch:
            flush()
    if pending:
        flush()
    return np.array(names), np.concatenate(features)


def policy_encoder(checkpoint):
    import jax.numpy as jnp
    from openpi.policies import policy_config
    from openpi.training import config

    policy = policy_config.create_trained_policy(config.get_config("pi05_libero"), checkpoint)
    paligemma = policy._model.PaliGemma
    encoder = paligemma.img if hasattr(paligemma, "img") else paligemma["img"]

    def encode(images):
        # Same scaling the policy applies to uint8 images.
        tokens, _ = encoder(jnp.asarray(images, jnp.float32) / 255.0 * 2.0 - 1.0, train=False)
        return np.asarray(tokens.astype(jnp.float32))

    return encode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path,
                        default=Path.home() / "misc/cache/openpi/openpi-assets/checkpoints/pi05_libero")
    args = parser.parse_args()
    names, features = extract(args.folders, policy_encoder(args.checkpoint))
    np.savez(args.output, names=names, features=features)
    print("Saved {} {} to {}".format(len(names), features.shape, args.output), flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Recompute pi05's internal features for every saved policy query, for SAFE.

Run on the server with ~/misc/openpi/.venv/bin/python, with the policy server
stopped. No simulator is used. Each query is rebuilt from the saved images,
readings, instruction and seed, and the policy is run again, one query at a
time. A new process does not repeat the saved actions exactly, not even with
openpi's own code (26 Dec), so a run is rejected only when its typical (median)
query differs by more than the limit. Every query's difference is saved.

Features are the action expert's last-layer outputs, the input to the velocity
head: (first, last) flow step by (first, last) action of the plan.
"""

import argparse
import json
import math
import os
from pathlib import Path

import numpy as np

import branch_fault_recovery as branch

FLOW_STEPS = 10
# Largest allowed median, over a run's queries, of the largest difference between
# a recomputed and a saved action. It was first a limit on every query; that
# failed on the first server check and was changed on 26 Dec.
TOLERANCE = 0.01


def quat2axisangle(quat):
    """Same conversion as openpi's LIBERO client."""
    quat = np.array(quat, dtype=np.float64)
    quat[3] = min(1.0, max(-1.0, quat[3]))
    den = np.sqrt(1.0 - quat[3] * quat[3])
    if math.isclose(den, 0.0):
        return np.zeros(3)
    return (quat[:3] * 2.0 * math.acos(quat[3])) / den


def queries(data, label, seed_offset=0):
    """(policy inputs, seed) for every saved query of one run."""
    out = []
    for q, step in enumerate(data["query_step"]):
        step = int(step)
        inputs = {
            "observation/image": data["query_image"][q],
            "observation/wrist_image": data["query_wrist_image"][q],
            "observation/state": np.concatenate((data["robot0_eef_pos"][step],
                                                 quat2axisangle(data["robot0_eef_quat"][step]),
                                                 data["robot0_gripper_qpos"][step])),
            "prompt": label["instruction"],
        }
        seed = branch.policy_seed(label["task_id"], label["init_state_id"], step)
        out.append((inputs, (seed + seed_offset) % 2**32))
    return out


def run_queries(items, infer, batch):
    """infer(list of up to `batch` queries) -> (features, actions)."""
    features, actions = [], []
    for i in range(0, len(items), batch):
        f, a = infer(items[i:i + batch])
        features.append(f)
        actions.extend(a)
    return np.concatenate(features).astype(np.float16), np.stack(actions)


def run_paths(folder):
    return [p for p in sorted(folder.glob("*.json")) if p.name != "settings.json"]


def extract(folder, parts, infer, batch, tolerance=TOLERANCE):
    """Features of every run, one file per run so that a stopped job resumes."""
    paths = run_paths(folder)
    if not paths:
        raise RuntimeError("No finished runs in {}".format(folder))
    parts.mkdir(parents=True, exist_ok=True)
    for number, path in enumerate(paths, 1):
        part = parts / (path.stem + ".npz")
        if not part.exists():
            label = json.loads(path.read_text())
            with np.load(path.with_suffix(".npz"), allow_pickle=False) as data:
                items = queries(data, label)
                saved = data["query_chunk"]
                features, actions = run_queries(items, infer, batch)
            differences = np.abs(actions - saved).max(axis=(1, 2))
            if not np.median(differences) <= tolerance:
                raise RuntimeError("{}: recomputed actions typically differ by {:.4f} (allowed {})".format(
                    path.stem, np.median(differences), tolerance))
            temporary = parts / (path.stem + ".partial.npz")
            np.savez(temporary, features=features, differences=differences)
            os.replace(temporary, part)
        if number % 50 == 0 or number == len(paths):
            print("runs {}/{}".format(number, len(paths)), flush=True)
    features, differences, offsets = [], [], [0]
    for path in paths:
        with np.load(parts / (path.stem + ".npz")) as done:
            features.append(done["features"])
            differences.append(done["differences"])
        offsets.append(offsets[-1] + len(features[-1]))
    differences = np.concatenate(differences)
    print("queries={} median_difference={:.5f} over_limit={} largest={:.5f}".format(
        len(differences), np.median(differences), int((differences > tolerance).sum()),
        differences.max()), flush=True)
    return {"names": np.array([p.stem for p in paths]), "features": np.concatenate(features),
            "query_offsets": np.array(offsets), "differences": differences}


def check(folder, infer, batch, count=3):
    """Print how well a few runs reproduce, and how badly a wrong seed does."""
    paths = run_paths(folder)
    for path in paths[::max(1, len(paths) // count)][:count]:
        label = json.loads(path.read_text())
        with np.load(path.with_suffix(".npz"), allow_pickle=False) as data:
            saved = data["query_chunk"]
            right = run_queries(queries(data, label), infer, batch)[1]
            wrong = run_queries(queries(data, label, seed_offset=1), infer, batch)[1]
        print("CHECK {} same_seed_difference={:.5f} wrong_seed_difference={:.5f} allowed={}".format(
            path.stem, np.abs(right - saved).max(), np.abs(wrong - saved).max(), TOLERANCE), flush=True)


def diagnose(folder, methods, count=3):
    """For a few runs, how each way of running the policy compares with what was saved.

    methods: name -> (infer, batch)
    """
    paths = run_paths(folder)
    for path in paths[::max(1, len(paths) // count)][:count]:
        label = json.loads(path.read_text())
        with np.load(path.with_suffix(".npz"), allow_pickle=False) as data:
            saved, steps, items = data["query_chunk"], data["query_step"], queries(data, label)
            for name, (infer, batch) in methods.items():
                error = np.abs(run_queries(items, infer, batch)[1] - saved)
                per_query = error.max(axis=(1, 2))
                query, row, column = np.unravel_index(int(error.argmax()), error.shape)
                print("DIAG {} {} max={:.5f} median={:.5f} over_limit={}/{} "
                      "worst_at_step={} action_row={} action_dim={}".format(
                          path.stem, name, per_query.max(), np.median(per_query),
                          int((per_query > TOLERANCE).sum()), len(per_query),
                          int(steps[query]), row, column), flush=True)


def policy_backend(checkpoint, batch, policy=None):
    """openpi's sampling loop, written out so the last layer can be returned."""
    import einops
    from flax import nnx
    import jax
    import jax.numpy as jnp
    from openpi.models import model as _model
    from openpi.models.pi0 import make_attn_mask
    from openpi.policies import policy_config
    from openpi.training import config

    if policy is None:
        policy = policy_config.create_trained_policy(config.get_config("pi05_libero"), checkpoint)
    model = policy._model

    def run(model, observation, noise):
        observation = _model.preprocess_observation(None, observation, train=False)
        size, horizon = noise.shape[0], model.action_horizon
        prefix, prefix_mask, prefix_ar = model.embed_prefix(observation)
        _, cache = model.PaliGemma.llm([prefix, None], mask=make_attn_mask(prefix_mask, prefix_ar),
                                       positions=jnp.cumsum(prefix_mask, axis=1) - 1)
        x, time, dt, kept = noise, jnp.asarray(1.0), -1.0 / FLOW_STEPS, []
        for step in range(FLOW_STEPS):
            suffix, mask, ar, cond = model.embed_suffix(observation, x, jnp.broadcast_to(time, size))
            full = jnp.concatenate([einops.repeat(prefix_mask, "b p -> b s p", s=suffix.shape[1]),
                                    make_attn_mask(mask, ar)], axis=-1)
            positions = jnp.sum(prefix_mask, axis=-1)[:, None] + jnp.cumsum(mask, axis=-1) - 1
            (_, out), _ = model.PaliGemma.llm([None, suffix], mask=full, positions=positions,
                                              kv_cache=cache, adarms_cond=[None, cond])
            out = out[:, -horizon:]
            if step in (0, FLOW_STEPS - 1):
                kept += [out[:, 0], out[:, -1]]
            x, time = x + dt * model.action_out_proj(out), time + dt
        return jnp.stack(kept, axis=1).astype(jnp.float32), x

    compiled = nnx.jit(run)

    def infer(items, batch=batch):
        count = len(items)
        items = items + [items[-1]] * (batch - count)   # fixed size, compiled once
        rows = [policy._input_transform(dict(inputs)) for inputs, _ in items]
        stacked = jax.tree.map(lambda *values: np.stack(values), *rows)
        observation = _model.Observation.from_dict(jax.tree.map(jnp.asarray, stacked))
        noise = jnp.concatenate([jax.random.normal(
            jax.random.split(jax.random.key(seed))[1], (1, model.action_horizon, model.action_dim))
            for _, seed in items])
        features, sampled = compiled(model, observation, noise)
        features, sampled = np.asarray(features)[:count], np.asarray(sampled)[:count]
        actions = [np.asarray(policy._output_transform(
            {"state": np.array(stacked["state"][i]), "actions": sampled[i]})["actions"])
            for i in range(count)]
        return features, actions

    def original(items):
        """openpi's own sampling, exactly as the policy server did it."""
        actions = []
        for inputs, seed in items:
            policy._rng = jax.random.key(seed)
            actions.append(np.asarray(policy.infer(dict(inputs))["actions"]))
        return np.zeros((len(items), 1)), actions

    infer.alternatives = {"openpi_itself": (original, 1),
                          "our_loop_one_at_a_time": (lambda items: infer(items, 1), 1),
                          "our_loop_batched": (infer, batch)}
    return infer


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, help="features file; needed unless --check")
    parser.add_argument("--check", action="store_true", help="try three runs and stop")
    parser.add_argument("--diagnose", action="store_true", help="compare three ways of running, and stop")
    parser.add_argument("--batch", type=int, default=1)
    parser.add_argument("--checkpoint", type=Path,
                        default=Path.home() / "misc/cache/openpi/openpi-assets/checkpoints/pi05_libero")
    args = parser.parse_args()
    if not (args.check or args.diagnose) and not args.output:
        parser.error("--output is needed")
    infer = policy_backend(args.checkpoint, args.batch)
    if args.diagnose:
        diagnose(args.folder, infer.alternatives)
        return
    if args.check:
        check(args.folder, infer, args.batch)
        return
    result = extract(args.folder, args.output.with_suffix(".parts"), infer, args.batch)
    np.savez(args.output, **result)
    print("Saved features {} to {}".format(result["features"].shape, args.output), flush=True)


if __name__ == "__main__":
    main()

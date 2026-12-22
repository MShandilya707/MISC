#!/usr/bin/env python3
"""Observe one unchanged simulator state many times and report what differs.

No policy server and no stepping after settling, so any difference comes from
how observations are produced, not from physics or the policy.
"""

import argparse
import os
from pathlib import Path
import sys

import checkpoint_portability_audit as portability
import recovery_pilot as shared


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.home() / "misc/openpi")
    parser.add_argument("--task", type=int, default=0)
    parser.add_argument("--repeats", type=int, default=300)
    args = parser.parse_args()
    os.environ.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / "misc/libero-config"))
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    sys.path.insert(0, str(args.repo / "third_party/libero"))
    import numpy as np
    from libero.libero import benchmark

    audit = portability.load_helper(Path(__file__).resolve().parent / "checkpoint_audit_v2.py")
    ref, _ = audit.load_reference(args.repo)
    suite = benchmark.get_benchmark_dict()["libero_spatial"]()
    env, _ = ref._get_libero_env(suite.get_task(args.task), 256, 7)
    try:
        env.reset()
        env.set_init_state(suite.get_task_init_states(args.task)[1])
        for _ in range(10):
            env.step(ref.LIBERO_DUMMY_ACTION)
        state = env.get_sim_state().copy()
        first = None
        changed = {key: 0 for key in shared.OBS_KEYS}
        largest = {key: 0.0 for key in shared.OBS_KEYS}
        elements = {key: 0 for key in shared.OBS_KEYS}
        for _ in range(args.repeats):
            observation = env.env._get_observations(force_update=True)
            current = {key: np.array(observation[key], dtype=np.float64) for key in shared.OBS_KEYS}
            if first is None:
                first = current
                continue
            for key in shared.OBS_KEYS:
                difference = np.abs(current[key] - first[key])
                if difference.any():
                    changed[key] += 1
                    largest[key] = max(largest[key], float(difference.max()))
                    elements[key] = max(elements[key], int((difference > 0).sum()))
        if not np.array_equal(state, env.get_sim_state()):
            raise RuntimeError("Simulator state moved during the probe")
        for key in shared.OBS_KEYS:
            print("{:28s} differed in {}/{} repeats; largest difference {}; most values changed {}".format(
                key, changed[key], args.repeats - 1, largest[key], elements[key]))
    finally:
        env.close()


if __name__ == "__main__":
    main()

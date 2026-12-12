# Bounded natural-failure opportunity screen

Prepared 12 December 2026, Asia/Singapore. Execution is pending GPU availability. This uses the unchanged, source-hash-checked collector; it is not another hold calibration or a recovery efficacy experiment.

## Fixed development protocol

| Item | Specification |
| --- | --- |
| Purpose | Determine whether natural continuation failures and useful pre-failure checkpoints occur often enough for a small response study |
| Policy | Frozen pi05_libero, existing explicit per-request JAX seed adapter |
| Tasks | LIBERO Spatial task IDs 4 and 7, already designated development tasks |
| Fresh initial-state IDs | 3, 4, 5, 6, 7, 8, 9, 10 on each task: 16 episodes total |
| Randomness | Existing simulator seed 7 and collector's deterministic task/initial-state/step request-key schedule; no seed search |
| Execution | Ten settling steps, then at most 220 policy control steps; five-step replanning |
| Checkpoints | Task 4: steps 45 and 75; task 7: steps 35 and 75. Save only if not already ended/successful; at most 32 checkpoints |
| Logging | Both cameras, finite numeric traces, action/query provenance, full-state snapshots, and separate offline goal/pose/contact audits |
| Controls | Restored observation equality and recorded-tail replay at every available checkpoint |

Retain every episode, including failures and invalid software executions. Report software faults separately; do not silently replace them with extra favorable cases. Keep all checkpoints/branches from a trunk together in any future data partition. This small development screen establishes neither a calibrated failure probability nor task-generalization performance.

Review success/failure counts, failure mechanisms, coverage and video/label agreement before choosing responses. A checkpoint in a failing episode is not automatically a state that is already failed or unrecoverable. If all 16 nominal episodes succeed, stop extending the nominal seed list and define a separate controlled-stress protocol before executing it. Do not train a failure classifier on a one-class collection or search seeds until a preferred intervention wins.

## Resource preflight

On aav-sim:

```bash
nvidia-smi
ss -ltnp 'sport = :18765'
```

The latest check showed 12,552/16,303 MiB allocated, about 60% GPU utilization and no listener at 18765. That is not enough headroom to launch this project's large policy alongside the active workload. Leave unrelated ECM27, desktop, Reemo and monitoring jobs intact. Recheck when a slot is available or arrange a university allocation and its own environment preflight. Do not assume two A800s are immediately accessible or combine their VRAM as one device.

## Commands once resources are available

Pull committed code on aav-sim before starting either process:

```bash
git -C "$HOME/misc/code" pull --ff-only
```

If the matching seeded policy server is already listening, reuse it; the collector verifies its metadata. Otherwise start it in a dedicated SSH terminal after the resource check:

```bash
cd "$HOME/misc/openpi"
XLA_PYTHON_CLIENT_PREALLOCATE=false \
uv run --no-sync python "$HOME/misc/code/serve_seeded_policy.py" --port 18765
```

Wait for `Seeded policy ready at 127.0.0.1:18765`. In a second terminal:

```bash
cd "$HOME/misc/openpi"
export LIBERO_CONFIG_PATH="$HOME/misc/libero-config"
export MUJOCO_GL=egl
export PYOPENGL_PLATFORM=egl
mkdir -p "$HOME/misc/logs"
set -o pipefail
misc_screen_log="$HOME/misc/logs/failure_screen_$(date -u +%Y%m%dT%H%M%SZ).log"

examples/libero/.venv/bin/python -u \
  "$HOME/misc/code/collect_independent_trunks.py" \
  --source-run "$HOME/misc/runs/checkpoint_audit_20261211T151247_911700Z" \
  --init-state-ids 3 4 5 6 7 8 9 10 \
  2>&1 | tee "$misc_screen_log"
```

The collector creates a fresh timestamped output directory. Preserve it and review the terminal summary/report before launching any branch expansion. Large raw-camera archives can remain on the execution host for this first review; report, traces, audit logs and selected videos can be transferred separately. Git ignores the run folders; they still need a separate durable backup.

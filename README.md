# misc

GitHub remote: `https://github.com/MShandilya707/MISC.git`. Use HTTPS for Git operations. SSH access to execution hosts remains a separate connection.

Research code and protocols for failure prediction and intervention selection around a frozen vision-language-action policy. Current development uses pi0.5 and LIBERO; the intended responses are continue, acquire evidence, bounded local correction, deliberate strategy selection and human assistance.

This is a developing experimental platform. The response definitions and implementation candidates are not yet validated strategies, five-status ground-truth labels or a demonstrated new method. See `novelty_watch.md` for the working contribution and unresolved comparisons.

## Current evidence

As of 12 December 2026 (Asia/Singapore):

- GPU policy inference, both simulator cameras and clean-task integration work on aav-sim.
- The complete-state restore protocol passes the recorded selected replay controls, including the earlier same-host fresh-process audit. Cross-machine replay has not been established.
- Four fresh nominal episodes on two development tasks succeed; all eight selected fixed-action replay controls match.
- The version-2 short motion calibration contains 24 checkpoint/probe cells and two repetitions per cell. All repeat arrays match exactly on the inspected files. Zero pose delta is not a fixed position hold.
- Earlier hold/retract pilots contain both rescues and harms on selected states. They do not establish efficacy, calibrated prediction or novelty.

Detailed records are in `progress/2026-12-12.md` and the dated review documents. Historical proposals remain marked as such; the latest completed evidence does not turn them into validated protocols.

## Code and artifact locations

Keep this repository separate from bulky artifacts. The current Windows working directory is the `misc` subdirectory of the project. After connecting GitHub, clone this repository on Linux into `~/misc/code`; existing `~/misc/scripts` copies can remain as historical working copies, but new runs should name the checked-out code path explicitly. Do not move or rewrite old run folders.

| Linux location | Purpose | Version control |
| --- | --- | --- |
| `~/misc/code` | This repository: scripts, protocols, reviewed summaries, progress | Git |
| `~/misc/openpi` | Existing upstream checkout and its policy environment | Record upstream commit/patches; do not vendor its contents here |
| `~/misc/openpi/examples/libero/.venv` | Existing simulator environment | Recreate per host; record package versions |
| `~/misc/runs` | Immutable timestamped experiment artifacts | External storage; retain checksums and locations in reviewed manifests |
| `~/misc/cache`, `~/misc/data` | Weights and datasets | External storage |
| `~/misc/logs`, `~/misc/libero-config` | Logs and host-specific paths | External storage; track reusable templates when added |

Scripts currently remain adjacent at repository root because they import one another and compare their source hashes. Do not reorganize or reformat the pinned helpers casually. Some original report paths still refer to `~/misc/scripts`; source identity uses file bytes, while historical paths should stay intact.

## Existing environments

The verified aav-sim setup uses separate environments:

| Purpose | Recorded versions |
| --- | --- |
| Policy server | Python 3.11.16, JAX 0.5.3, pi05_libero checkpoint |
| Simulator | Python 3.8, MuJoCo 3.2.3, robosuite 1.4.1 |

The OpenPI commit, evaluator/helper hashes and server metadata are recorded by the existing source runs. Dependency locks, upstream revisions and model references must accompany a reproducible release; a package listing alone is insufficient. The university's two A800 GPUs require their own coordinated access, environment setup and preflight. Copying a virtual environment between hosts is not the workflow.

## Experiment discipline

1. Make the change, run the checks appropriate to it and commit the exact code before a new experiment.
2. Pull that commit on the execution host. Record Git commit, dirty status and any patch, configuration, seeds, simulator/policy versions, host/GPU, model reference and source-run identifiers in the run manifest. Existing scripts record source hashes but do not yet all capture Git metadata automatically.
3. Write results into a new timestamped folder outside the repository. Preserve failed/partial executions and report software faults separately from manipulation outcomes.
4. Verify restore and repeat controls before interpreting a branch. Use equal elapsed offsets when comparing truncated motion traces.
5. Commit reviewed small summaries, manifests and daily decisions. Keep all trace/video/snapshot archives out of Git, with a separate durable backup. Ignoring an artifact does not back it up.

Policy inference and simulation can communicate over SSH port forwarding when split across machines. Keep the existing policy port convention at 127.0.0.1:18765 and leave unrelated services alone. Whether the same checkpoint and software reproduce on the cluster remains a test, not an assumption.

## Scientific boundaries

Deployment inputs are permitted camera history, instruction, proprioception, actions/features and remaining budgets. Simulator object poses, contacts and true success predicates belong to offline auditing. Their availability does not establish a deployable applicability detector or verifier.

Preserve the official LIBERO success predicate for benchmark comparisons. It does not by itself certify a released or stably resting placement. Report extra physical diagnostics separately. Compare interventions against continuation and account for both rescue and harm, motion/wait time, inference latency and human effort.

`compare_checkpoint_hold.py` is the next, unvalidated controller test: zero delta versus a bounded feedback controller targeting the checkpoint EEF position/orientation, keeping the recorded gripper input. It uses the reviewed calibration driver without changing its source, checks the installed orientation convention, logs a tiny orientation-refresh offset required by the zero-input semantics, records Git identity and rejects an uncommitted checkout. Run `python -m unittest discover -s tests -v` for its mathematical/logging regressions (NumPy and SciPy required; no simulator). The test covers five control steps, not an extended human wait or recovery trial.

The first calibration does not validate this new hold candidate. Large-scale collection and monitor training remain gated on useful response opportunities and a defensible contribution relative to the nearest work.

The subsequent fixed 16-episode nominal screen produced no failures (20/20 successes across the two fresh nominal collections). `controlled_stress_pilot_protocol.md` defines the next small gripper-command-dropout screen; `screen_gripper_dropout.py` implements it with clean-source, repeat and recorded-action replay checks. It retains fault state in checkpoint metadata, logs requested/applied actions separately and keeps injected-fault metadata out of policy inputs. This is a controlled development fault study, not recovery efficacy or natural-failure prevalence. Run the test suite before changing fault semantics; simulator execution of this new pilot is pending.

As of 13 December, attempted fault-screen execution stopped before any fault: a step-zero live action differs from history by about 0.000976 despite matching input/key; repeated live chunks agree exactly. The cause remains unresolved. `collect_session_reference.py` prepares a separate nominal reference under the current server using unchanged collection code, preserving historical hashes and all new outcomes. It does not relax tolerances or establish full inference repeatability. Follow `next_session_handoff.md` for the current execution gate; clean trajectory controls remain required before fault interpretation.

The subsequent four-case session reference succeeded, but the server was restarted before its screen retry, which again failed at step zero. Full screens now enforce reference process identity and hash before simulation and around each rollout. Use `collect_session_reference.py --screen-after` to chain the same four-case reference and predeclared screen, retaining all nominal outcomes and launching only after four successes. This prevents reuse across a restarted server; it does not explain cross-process drift or validate same-process inference in advance. See the latest handoff for the command.

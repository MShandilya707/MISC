# Resume here: LIBERO setup on the A100

## End-of-night pause, 20 December

Mayank is considering stopping for the night before the LIBERO installation step. Completed, user-reported stages: cluster SSH access; project code transfer/branch repair; working laptop proxy/SSH reverse-forward download route; isolated policy environment with JAX GPU matrix computation; corrected model download and pi05 synthetic inference with three same-input/key calls agreeing. The last model report/timings have not been copied for independent inspection.

Next action is the `setup_cluster_libero.sh` transfer/execution from the immediately preceding chat instructions. The script is prepared and committed locally; neither its cluster upload nor simulator installation/rendering has been confirmed. Do not mark the simulator ready or launch research collection yet.

Code, environments, weights and run reports are files under ~/misc, configured to point into the account's HDD_POOL/mayank/misc namespace. SSH disconnection does not remove files. Persistence across stopping/deleting/recreating the allocation still depends on the provider's backing storage; the resolved path and filesystem for ~/misc have not been supplied in the latest user output. Verify `readlink -f "$HOME/misc"` and `df -h "$HOME/misc"` before making claims about allocation-recreation durability.

For an SSH-only pause, detach the allocation-specific tmux session with Ctrl+B then D. If no download/setup is running, the laptop proxy and reverse-forward tabs can be stopped with Ctrl+C. Restart those helpers before further package/model downloads. tmux preserves a session across SSH disconnection while its host/allocation remains active; it does not extend scheduler/provider allocation lifetime. No process or allocation has been stopped by the assistant. The next session should confirm the allocation is still available, reconnect, restore the download helpers if needed, then run the prepared simulator stage.

## Current host: A100 setup, 20 December

This section supersedes execution instructions for aav-sim below. The new cluster allocation has an idle A100 80 GB and Ubuntu 24.04.1. Project files reside in the user's HDD_POOL/mayank/misc namespace with a ~/misc alias. Initial GitHub proxy/DNS failures were worked around by transferring a Git bundle and using a loopback-only HTTP download proxy on the Windows laptop through an SSH reverse forward. Keep both laptop helper terminals open during downloads; no gateway access identifiers/passwords belong in Git.

The user reported successful JAX GPU computation and policy-environment completion, then confirmed `PI05 MODEL INFERENCE PASSED` with three same-input/key calls agreeing. These remain user-reported results; the final remote model report/timings have not been copied. The model-download helper now supports GCS CRC32C-only objects. OpenPI is pinned to 215abfb217dbac7d5f1273282331b9b1866c0479 for this new-host setup; historical checkout equivalence is not established.

Next: transfer and run `setup_cluster_libero.sh` from the local workspace to ~/misc on the cluster. The user command first runs Linux `bash -n`; the installer creates its own Python 3.8.20 environment and tests two-camera EGL rendering. Embedded Python syntax is checked locally; no live rendering pass has yet been reported. A rendering pass must precede policy-client integration/replay checks and experimental collection. Re-establish valid new-host provenance/path mapping before using old audit-dependent collection commands. Preserve all original source reports and tolerances.

## Historical aav-sim handoff (host-specific commands below)

## Latest blocker and corrected execution

The retry `gripper_dropout_20261213T121634_274214Z` stopped at step zero with maximum action error 0.000457672363 and exact repeated live chunks. Mayank confirmed the policy server **was restarted** after the 08:26 UTC reference collection. This retry therefore does not test the intended same-process comparison. The restart is a protocol break; the numerical mechanism behind cross-process drift is still unknown. No fault result has been established.

The harness now enforces the session-reference process identity (PID, start ticks, boot ID) and reference-report hash before simulator imports, then before/after every rollout. A stale server is rejected before the first simulation condition. Report schema 3 records this session control. Legacy historical collections without lineage remain usable for `--diagnostic-only`, but a full fault screen requires session lineage. Tolerances, collector, source helpers, fault design and policy adapter are unchanged.

After pushing and pulling the new committed code, use the currently running server and run the following in the simulator terminal. `--screen-after` collects the same four nominal cases and immediately launches the existing 24-continuation screen only if all four succeed and the same server is still active. All clean/repeat checks remain mandatory. A nominal failure is retained and stops the automatic launch; no replacement cases are selected.

```bash
cd "$HOME/misc/openpi"
mkdir -p "$HOME/misc/logs"
set -o pipefail
misc_session_log="$HOME/misc/logs/reference_and_dropout_$(date -u +%Y%m%dT%H%M%SZ).log"
examples/libero/.venv/bin/python -u \
  "$HOME/misc/code/collect_session_reference.py" \
  --history-run "$HOME/misc/runs/independent_trunks_20261212T161452_666901Z" \
  --diagnostic-run "$HOME/misc/runs/gripper_dropout_20261213T074104_656418Z" \
  --screen-after \
  2>&1 | tee "$misc_session_log"
```

Keep the server running throughout. If a clean mismatch occurs with verified unchanged process identity, stop refreshing references and investigate within-process inference/state behavior. No successful same-process full clean control has yet been demonstrated remotely.

## Earlier completed reference (superseded for a restarted server)

Latest console evidence, 13 December: `session_reference_20261213T082618_879689Z/collection` completed with four successes (134, 127, 119, 123 steps for 4/3, 4/4, 7/3, 7/4) and 8/8 recorded-action replay controls matched. The wrapper also printed completion after its server-identity checks. These are user-supplied execution results; the new raw artifacts have not been copied/independently inspected locally. This reference is separate from the historical nominal screen, with repeated case IDs rather than four new independent cases.

Keep the same policy server running. Run the existing `screen_gripper_dropout.py` with `--run "$HOME/misc/runs/session_reference_20261213T082618_879689Z/collection"`, without `--diagnostic-only`. It checks two clean shams for each source before that source's 5/15-step conditions, then audits repeated trajectories and available recorded-action replays. This is the predeclared 24-continuation fault screen, not an intervention trial. Stop on a clean mismatch; preserve errors and do not relax tolerances. The historical-versus-current inference cause is still unresolved. No code change or new implementation test is required for this command.

## Previous fresh-reference instructions (completed)

Updated 13 December 2026, Asia/Singapore. This section supersedes the overnight instructions below. Keep the current dedicated policy server running.

## Measured diagnostic and next action

The diagnostic `gripper_dropout_20261213T074104_656418Z` stopped at step zero of task 4/init 3, with zero physics actions applied and no injected fault. The input digest matches history and seed 2273918128 is acknowledged. Two repeated live requests match the first live chunk exactly, while the maximum action difference from history is 0.0009763676757812423. The cause remains unresolved; this one-input check does not establish trajectory-wide inference repeatability.

`collect_session_reference.py` creates an explicit new reference on the same four cases and seed schedule using the unchanged collector. It records historical/diagnostic hashes, Git identity and server PID/start time/boot ID. It retains new nominal failures and preserves old data and tolerances. Push the prepared commits from Windows, then pull on aav-sim:

```powershell
git -C "C:\Users\mayan\OneDrive\Pictures\Documents\ChatGPT\Experimental AAV Stuff\misc" push
```

In the simulator terminal, leaving the existing policy server running:

```bash
git -C "$HOME/misc/code" pull --ff-only
cd "$HOME/misc/openpi"
mkdir -p "$HOME/misc/logs"
set -o pipefail
misc_reference_log="$HOME/misc/logs/session_reference_$(date -u +%Y%m%dT%H%M%SZ).log"
examples/libero/.venv/bin/python -u \
  "$HOME/misc/code/collect_session_reference.py" \
  --history-run "$HOME/misc/runs/independent_trunks_20261212T161452_666901Z" \
  --diagnostic-run "$HOME/misc/runs/gripper_dropout_20261213T074104_656418Z" \
  2>&1 | tee "$misc_reference_log"
```

This runs four nominal episodes, no faults, into a new `session_reference_*/collection` folder with a lineage manifest. Review all four outcomes and replay checks before using the printed collection path as the dropout pilot's `--run`. Do not filter or replace newly failed cases; the existing fault screen requires successful nominal sources, so any new nominal failure requires review first.

Fresh collection is not enough: the dropout harness must reproduce each source's full clean trajectory before that source's fault conditions and check repeated trajectories. If the server process changes, pause for a new control decision; the existing dropout harness compares server metadata but does not itself enforce the wrapper's process identity. Process identity does not fingerprint weights, and a new reference does not explain the historical drift. Do not overwrite history, relax tolerances or silently pool revised reference outcomes with the earlier collection.

## Historical overnight handoff (superseded execution instructions)

Prepared 13 December 2026, Asia/Singapore, during the overnight session. Mayank paused further execution until the next morning session and plans to pursue cluster access from the following day onward. Preserve that session ordering; no reminder or background job is scheduled.

## Exact pause point

- The 16-episode nominal screen succeeded in all cases; its 32 checkpoint controls are reported passed. The report and four selected numeric traces have been copied and checked. There are 20 successes across the two fresh nominal collections, not a failed-class training dataset.
- The dropout pilot is implemented for four fixed cases, clean/5/15-step conditions and two identical repeats. It is not a recovery strategy or a predictor training run.
- The first remote attempt, `~/misc/runs/gripper_dropout_20261212T173852_215195Z`, stopped in its first clean condition: a new pre-fault action differed from the saved nominal reference beyond 1e-7. Input/seed checks had not raised before that action check. **No fault condition was reached.** The mismatch magnitude/cause is not yet known.
- Commit `ba48be4` adds detailed mismatch measurements and `--diagnostic-only`. Twelve local tests and Python 3.8 syntax checks pass. The diagnostic has not been run remotely.
- At the last GitHub check, remote main was `5d8f227`; `ba48be4` and this handoff therefore require a user-terminal push. Do not pull the old remote and assume the diagnostic option is present.
- Source traces, tolerances, policy weights and fault semantics have not been altered to make a control pass. Fixed-action physics replay and reproducibility of newly inferred actions are separate checks.

## End-of-session housekeeping

If the dedicated pi05 policy-server terminal is still running, stop **only that foreground server** with Ctrl+C to release the shared GPU overnight. Do not stop other projects, Reemo, desktop or monitoring services. The pilot client has already exited with an error. Keep its failed run folder and logs; they are control/infrastructure evidence, not manipulation-failure labels.

No remote process has been stopped by the assistant. A morning server restart must be recorded as a fresh process; it is not assumed to reproduce historical JAX outputs exactly.

## Next morning: bounded diagnostic first

1. Push pending commits from Windows PowerShell:

```powershell
git -C "C:\Users\mayan\OneDrive\Pictures\Documents\ChatGPT\Experimental AAV Stuff\misc" push
```

2. On aav-sim, pull and check both memory and actual processes/port:

```bash
git -C "$HOME/misc/code" pull --ff-only
nvidia-smi
ss -ltnp 'sport = :18765'
```

Use an agreed uninterrupted slot. Do not restart the large policy alongside an occupied GPU or terminate unrelated jobs. If the matching server is already listening, reuse it. If it is absent and resources are available, use one dedicated terminal:

```bash
cd "$HOME/misc/openpi"
XLA_PYTHON_CLIENT_PREALLOCATE=false \
uv run --no-sync python "$HOME/misc/code/serve_seeded_policy.py" --port 18765
```

Wait for `Seeded policy ready at 127.0.0.1:18765`.

3. In the simulator terminal run **only** the clean diagnostic:

```bash
cd "$HOME/misc/openpi"
mkdir -p "$HOME/misc/logs"
set -o pipefail
misc_diag_log="$HOME/misc/logs/dropout_clean_diagnostic_$(date -u +%Y%m%dT%H%M%SZ).log"

examples/libero/.venv/bin/python -u \
  "$HOME/misc/code/screen_gripper_dropout.py" \
  --run "$HOME/misc/runs/independent_trunks_20261212T161452_666901Z" \
  --diagnostic-only \
  2>&1 | tee "$misc_diag_log"
```

This runs one clean source case, with no injected fault. At an action mismatch, it prints/saves `ACTION MISMATCH DIAGNOSTIC`: step, per-component errors, reference/current action, input hashes, acknowledged seed and two repeated calls with the same captured input. No extra physics action is applied after the mismatch. Keep the current server running while reviewing that diagnostic so its live repeatability can be assessed within the same process.

4. Interpret before any full retry:

| Observation | Next decision |
| --- | --- |
| Live repeated chunks agree but differ from history | Investigate/pin historical-versus-current runtime/model differences. If a fresh reference is needed, create and version it explicitly; do not overwrite the old source or silently loosen checks. |
| Live repeated chunks differ despite identical inputs/key | Investigate inference RNG/state/backend repeatability before matched-seed outcome claims. |
| Request hashes differ or state checks fail | Diagnose the input/state reconstruction separately; it is not evidence about a gripper fault. |
| Clean diagnostic reproduces history | Review the saved control and then decide whether the full 24-continuation pilot can resume. A one-case diagnostic is not validation of all four sources. |

Keep the first debugging block bounded to roughly one focused hour, then reassess the cause and smallest next test rather than repeatedly rerunning the full pilot. Do not change a threshold merely until a test passes.

## Following day onward: university cluster

Mayank will coordinate access; no allocation or message has been initiated by the assistant. Request one A800 80 GB for the first environment/inference pilot; use both only when a measured workload benefits. Confirm the SSH/login method, scheduler/submission template, GPU allocation, wall time and storage constraints.

Preflight the Linux environment and keep source/model versions pinned. Recreate the policy and simulator environments; do not copy virtual environments. Copy explicit artifacts with checksums. Existing manifests contain aav-sim absolute paths, so add an explicit mapping/new-host manifest rather than rewriting history. Rerun the relevant state/image/policy controls before claiming cross-machine equivalence or combining results.

Cluster access addresses availability; it does not automatically solve the policy-reproduction discrepancy. Preserve that distinction in the research record.

## Writing and scientific priorities remain

- Professor discussion brief by 14 December; main contribution and strongest falsifier still need a defensible decision.
- Interim-report writing starts 15 December, using `interim_report_outline.md` while experiments continue.
- No more nominal seed expansion, hold gain sweeps, large branch generation or monitor training until the current evidence/opportunity gates are resolved.
- All five operating responses remain intended scope; no reliable recovery suite, calibrated harm guarantee or novel method has yet been demonstrated.

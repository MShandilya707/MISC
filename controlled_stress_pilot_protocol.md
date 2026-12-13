# Controlled stress pilot: transient gripper-close command dropout

Protocol prepared 13 December 2026, Asia/Singapore. Attempted execution stopped at a clean-control mismatch before any fault. This follows the predeclared decision to stop extending nominal seeds if the 16-episode screen supplies no failures.

## Trigger for this study

The user-supplied terminal output for `independent_trunks_20261212T161452_666901Z` reports 16/16 nominal successes on development tasks 4 and 7, initial-state IDs 3-10, and 32/32 replay controls matched. The earlier four nominal episodes also succeeded. These provide clean controls, not a failed-execution dataset or a population success guarantee. A single-class collection cannot establish discrimination or calibration for a failure predictor.

## Question and scope

Can a brief, declared failure to execute a grasp-close command produce interpretable missed-grasp/extraction errors, and does the frozen policy recover on its own before its original deadline? This is an opportunity screen for later response tests. It is not a new recovery method or evidence about natural deployment failure prevalence.

Start with one fault family instead of changing the camera, object physics and policy simultaneously. Gripper command dropout is relevant to the observed approach/extraction mechanism and uses ordinary controller inputs. No object teleportation, simulator reset or hidden-state correction is permitted.

## Predeclared small design

| Item | Planned choice |
| --- | --- |
| Source cases | Tasks 4 and 7, initial-state IDs 3 and 4 from the completed 16-episode screen: four fixed development cases |
| Conditions | Clean sham; five-step dropout; fifteen-step dropout |
| Trigger | First requested policy gripper command > +0.5 after settling; observe that command causally before execution |
| Fault | During the one dropout window, replace only the applied gripper input with the validated open command (-1); preserve the requested six-axis pose action |
| Duration | Five or fifteen control steps, inclusive of the trigger action: 0.25 or 0.75 simulated seconds at 20 Hz |
| Fault persistence | Exactly one window; normal gripper commands resume afterward; no repeated fault until failure |
| Randomness | Same existing per-task/initial-state/global-step request seed schedule across conditions; no selection of favorable seeds |
| Repetitions | Two identical runs per source/condition to audit reproducibility: 24 full continuations, not 24 independent samples |
| Deadline | Same original 220 policy steps after ten settling steps; fault time consumes that budget |
| Primary endpoint | Unchanged LIBERO success before that deadline; missed grasp alone is not terminal task failure |

The first four nominal development traces already inspected show finger opening decreasing after requested positive commands, consistent with +1 closing. Before executing on the new source cases, verify their gripper/controller implementation and recorded action/proprioception evidence. Do not assume action_spec alone proves the actuator semantics. Ineligible cases (no close event, insufficient remaining time or unsupported interface) are reported, not replaced after inspecting outcomes.

The new four source traces have now been checked: first closing-command steps are 52, 54, 34 and 29 for (task 4/init 3), (4/4), (7/3), (7/4). The preceding five requested gripper inputs are negative in every case, and the opening proxy decreases after the positive command. The script also checks the live action specification, reference open command, controller/model identity and installed gripper interface, saving the formatter source without calling it for inspection (it may mutate state).

## Required controls and logging

1. Preserve source/controller/policy/helper versions and verify the clean sham against the saved nominal actions, states, policy-query inputs and outcome. If it differs, stop before attributing a result to the fault.
2. Record requested policy commands and actually applied commands separately. The fault flag, duration and applied-command override are offline experimental metadata; do not expose them as privileged runtime monitor inputs. A future monitor may see permitted RGB/proprioception and its requested action history.
3. Verify that all pre-trigger states and queries match their clean reference. Keep policy weights, camera processing and all six pose commands unchanged by the fault injector; later policy actions may legitimately differ because observations differ.
4. Save both views, full finite numeric traces, gripper positions, query seeds/input hashes, actual goal components and offline object/contact evidence. Repeat controls must compare complete traces and outcomes.
5. If saving branch checkpoints, include pending policy actions and the external fault schedule/state explicitly. Fixed recorded-action replay can replay applied actions; a new adaptive branch must also honor the remaining fault window. The old snapshot alone does not encode an external fault scheduler.
6. Separate software faults from manipulation outcomes. Record all cases and conditions, including continued success; do not tune duration until a desired number of failures appears.

## Decision after the pilot

- If task failures and interpretable pre-failure opportunities appear, inspect them alongside sham successes and autonomous self-recoveries before specifying one bounded correction and its runtime applicability rule.
- If all runs still succeed, report robustness to this particular fault/duration range. Stop this small pilot and decide explicitly whether to test a different fault family or severity; do not silently expand this grid or present intermediate mistakes as failed tasks.
- Do not train or claim calibration from this pilot. Fault-induced failures must remain distinguished from natural failures, and any eventual training/evaluation protocol must test shortcuts and condition transfer.

All five operating responses remain the intended system scope. This first fault family concerns grasp execution and does not validate re-observation, slow diagnosis, human takeover, or their relative value. Novelty and intervention benefit remain separate research gates.

## Execution after pushing/pulling the committed implementation

Execution is currently gated on the explicit session-reference collection in `next_session_handoff.md` and review of its outcomes. Keep that server running. The script checks server metadata and does not load another policy. After that review, replace the placeholder below with the newly printed collection path:

```bash
git -C "$HOME/misc/code" pull --ff-only
cd "$HOME/misc/openpi"
set -o pipefail
misc_dropout_log="$HOME/misc/logs/gripper_dropout_$(date -u +%Y%m%dT%H%M%SZ).log"

examples/libero/.venv/bin/python -u \
  "$HOME/misc/code/screen_gripper_dropout.py" \
  --run "$HOME/misc/runs/session_reference_20261213T082618_879689Z/collection" \
  2>&1 | tee "$misc_dropout_log"
```

EGL/LIBERO defaults are set by the script if unset. Local tests cover the trigger window, no repeat injection, pose preservation, raw gripper inputs, clean-source matching, mismatch rejection, deterministic repeats and fixed replay with applied actions. A mocked plant is not a validation of physical effect; actual simulator results are still pending. New snapshots explicitly carry fault_runtime and an empty queue at selected query boundaries; old recovery-pilot loaders must not interpret them as ordinary nominal snapshots.

## Current blocker: historical clean-policy reproduction

The first remote attempt (`gripper_dropout_20261212T173852_215195Z`) stopped in its first clean condition: a newly inferred pre-fault action differed from the saved nominal action beyond 1e-7. The earlier input/seed checks had not raised. No fault condition was reached. The original error lacked numerical comparison diagnostics, so its cause has not been established and the tolerance has not been relaxed.

Run the same command with `--diagnostic-only` before resuming the full pilot. This tests one clean source case, with no fault. On an action mismatch it saves/prints the step, component errors, action values, request digests and two repeated live calls using the same captured input and seed, without executing another physics action. `action_mismatch.json`, `action_mismatch.npz`, `mismatch_request.npz` and repeat chunks remain in that diagnostic run folder. These measurements distinguish historical-output drift from within-process inference instability; they do not by themselves identify the cause.

Do not treat fixed-action physics replay as proof of cross-process policy-inference equivalence. Diagnose numerical/backend differences or sampling/state changes before deciding whether a new explicitly versioned reference is appropriate. Preserve the original source and failed run; do not overwrite reference actions to make a control pass.

## Diagnostic finding and explicit reference revision

The diagnostic `gripper_dropout_20261213T074104_656418Z` stopped at step zero, before applying any physics action. The input digest matches the historical query and the seed is acknowledged. Two repeated live calls match the first live chunk exactly, while the maximum historical action difference is 0.0009763676757812423. Both displayed arrays are float64; that does not establish internal inference precision. The backend/model cause remains unresolved, and this one-input check does not certify full-trajectory policy repeatability.

Create a new reference using `collect_session_reference.py`, without changing the collector, task/initial-state IDs, seed schedule, policy or tolerances. Preserve history and diagnostic evidence, link their hashes into the new lineage manifest, and record the current listener process identity before/after collection. Keep all four new nominal outcomes, including any failure. Do not declare the new reference a reproduction of history, silently pool revised outcomes, or select replacement cases after observing results.

Review this collection before any full pilot. The existing harness checks each source's complete clean sham before that source's fault conditions, plus repeated trajectories. If clean repeatability fails, stop and investigate. A new reference does not explain or repair the historical discrepancy.

The new collection has now completed with four nominal successes and 8/8 reported replay matches; the wrapper printed completion after its server-identity gate. Its user-supplied console results meet the declared nominal-outcome gate for retrying the existing fault screen. New raw artifacts await local inspection. Use the exact new collection path above and keep the same server running. The subsequent full clean-sham/repeat checks remain necessary; no fault outcome has yet been established.

## Restart clarification and enforced session control

The next retry failed at step zero after the user confirmed a server restart. The 08:26 UTC collection is therefore no longer a same-process reference for the current server. Do not rerun the earlier command against it. Follow the latest command in `next_session_handoff.md`: `collect_session_reference.py --screen-after` creates a new reference and immediately invokes the unchanged 24-continuation design after the four successful nominal outcomes and replay gates. No failed nominal case is filtered or replaced.

The full pilot now requires matching reference lineage/report hash and live listener PID/start ticks/boot ID before simulator imports and around every rollout. Diagnostic-only legacy sources remain available. This enforces the intended session constraint; it does not establish the numerical mechanism of cross-process drift or guarantee same-process repeatability. Clean mismatches with an unchanged process require investigation, not another automatic reference refresh. No tolerances, fault semantics or frozen-policy adapter were changed.

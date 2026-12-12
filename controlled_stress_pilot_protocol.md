# Controlled stress pilot: transient gripper-close command dropout

Protocol proposal prepared 13 December 2026, Asia/Singapore. Implementation and execution are pending. This follows the predeclared decision to stop extending nominal seeds if the 16-episode screen supplies no failures.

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

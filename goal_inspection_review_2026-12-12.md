# Goal inspection: verified endpoints and next development collection

12 December 2026, Asia/Singapore. Reviewed the copied `goal_inspection_20261212T122358_680558Z` report, all three installed source extracts and both final camera views for each of the nine branches. No new physics rollout was performed locally.

## Integrity and scope

The report is complete, all nine final geometric predicate outcomes agree with the saved pilot, and the maximum recorded state-readback error across sampled frames is zero. The diagnostic script SHA256 matches the local script. Report SHA256: `4fa6f83807a35ac98d97b7657ae6da910f02f621f55f645840ec0a0aa188a2fc`.

This is static geometric inspection of recorded states, not a second complete-state replay audit. It does not prove the physical cause of a failed grasp or the effectiveness of a recovery strategy.

## Exact installed endpoint

All three inspected cases have the goal `on(akita_black_bowl_1, plate_1)`. The installed `On` dispatch calls the plate object's `check_ontop(bowl)`. For these object/object states, that returns the conjunction of:

1. Plate body-centre height is no greater than bowl body-centre height.
2. The plate's object-contact check reports contact with the bowl.
3. Horizontal distance between their body centres is **strictly less than 0.03 m**.

This is the rule in the supplied installed source, not an inferred universal placement threshold. Site-based goals can use different code. The rule includes no explicit gripper-release or stability/dwell requirement.

## Final-state evidence

Contact counts below refer to recorded native contact entries involving the named collision geoms; these are descriptive contacts, not contact-force measurements.

| Task / checkpoint / repeat | Arm | Saved and reconstructed success | XY centre distance (mm) | Bowl-plate contact entries | Gripper-bowl contact entries |
| --- | --- | --- | ---: | ---: | ---: |
| 4 / 45 / 1 | Continue | False | 400.958 | 0 | 0 |
| 4 / 45 / 1 | Hold | True | 4.191 | 1 | 8 |
| 4 / 45 / 1 | Retract | True | 23.069 | 1 | 6 |
| 4 / 75 / 1 | Continue | True | 20.135 | 1 | 10 |
| 4 / 75 / 1 | Hold | False | 377.071 | 0 | 0 |
| 4 / 75 / 1 | Retract | False | 456.697 | 0 | 0 |
| 7 / 35 / 0 | Continue | True | 16.950 | 1 | 4 |
| 7 / 35 / 0 | Hold | True | 19.329 | 1 | 4 |
| 7 / 35 / 0 | Retract | False | 33.581 | 3 | 0 |

The three failed drawer branches have bowl contacts with `wooden_cabinet_1_g16`, no bowl-plate contact, and the bowl far from the plate. Both camera views support the description **incomplete extraction/transport, with the bowl remaining at the cabinet**. The exact cause (missed enclosure, obstructed contact, approach geometry or another mechanism) remains unproven. Do not label a particular mechanical jam from these endpoint records.

The failed stove retract branch has bowl-plate contact and positive bowl-minus-plate centre height (7.727 mm). Its horizontal offset exceeds the strict limit by **3.581 mm**. This is sufficient to explain the false final predicate. At relative offsets 90 and 185 the bowl is in contact with the plate with XY offsets about 33.565 and 33.581 mm. The sampled record therefore supports **plate-contacting placement outside the benchmark alignment limit**, not an object dropped off the table or a failure caused by absence of plate contact.

That 3.581 mm is the amount by which a predicate boundary is exceeded; it is not a proposed executable correction distance. Executing a reliable correction could require regrasping and more substantial motion. The original action sequence's causal reason for producing this placement is still unknown.

All five successful endpoints also contain gripper-bowl contact entries. That does not by itself prove a secure or load-bearing grasp, but it means the endpoint cannot establish complete release. Keep the official benchmark outcome unchanged. If release and stability matter for physical deployment, define and evaluate them as additional outcomes rather than relabeling these benchmark successes as failures.

## Annotation rules now supported

- Preserve benchmark success/failure and its exact predicate components separately from physical-event annotations.
- Use 'incomplete extraction/transport' for the inspected drawer failures and 'plate-contacting alignment-limit failure' for the inspected stove retract endpoint, with the evidence scope stated.
- Mark unsupported physical causes unknown. Keep local macro completion, task success, gripper release and stability distinct.
- Rescue/harm remain paired outcome descriptions under the declared seeded protocol. The three inspected cases were selected for diagnosis; they are not independent evidence of a deployable trigger, calibrated harm bound or five-status classifier.
- Preserve the 30 mm rule; do not relax it to make the video look successful or use the privileged geometry as a runtime monitor input.

## Next bounded collection: four new nominal development episodes

Prepared `collect_independent_trunks.py`. Defaults are Spatial tasks 4 and 7, each with initial-state indices 1 and 2. The original pilot used index 0. These are new development source states, not final-test tasks or a statistical independence guarantee.

Collect only frozen-policy nominal execution, with the existing 10 settling steps, 220-step horizon and five-step replanning. There are **no recovery macros or injected disturbances**. Record both raw RGB streams and review videos, robot poses/gripper positions, actions/states, request seeds/input hashes, actual goal checks and offline-only object/contact labels.

Predeclared checkpoint requests are task 4: steps 45 and 75; task 7: steps 35 and 75. Capture the audited integration-plus-runtime snapshot at empty action-queue boundaries. If execution ends or succeeds before a requested checkpoint, report the missing coverage rather than moving the checkpoint after inspecting the outcome. Maximum checkpoint count is eight.

At every available checkpoint, compare restored raw observation hashes and replay the recorded low-level tail using the existing audited restoration procedure. This is a same-environment fixed-action control; it does not substitute for future fresh-process or newly sampled branch controls. Report the actual controls tested, including zero-coverage cases.

The collector is a new manifest format and must not be passed to the old v2-only recovery pilot. Pin helper/server/source identities. A mismatch or failed replay stops collection for inspection.

Local validation passed: Python 3.8 syntax and CLI, seed separation over the planned query grid, mocked nominal execution, trace/image/label alignment, early-success checkpoint omission, replay-failure rejection and cleanup. Actual MuJoCo execution is pending on aav-sim.

After reviewing the four episodes, define one applicable phase-specific correction and its verifier before branching. For drawer approach this may be withdrawal/re-approach with explicit gripper/applicability rules; the placement response needs a viable visual target estimate and object-retention checks. Parameters remain unvalidated. Do not simply expand the old blind retract pilot. A bounded branch stage can then compare continue, matched hold and the validated correction, with repeated seeded continuations and explicit invalid/applicability outcomes.

This collection supports correct labels and response development. It is not a novelty decision, a trained monitor, or a positive efficacy result.

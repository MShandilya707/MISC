# First recovery-pilot evidence review

12 December 2026, Asia/Singapore.

Source: `misc/runs/recovery_pilot_20261211T161127_798864Z/`, copied from aav-sim. Report SHA-256: `07fd1bd3cab188e6c1596d69c8e0e1219bc277c55d8a8f8b9fb6d6aed6e902b1`.

## What was checked

The copied folder contains one report, 45 MP4 videos and 45 NPZ traces. All 45 videos were decoded to check frame counts. Every trace contains finite actions/states, its action count agrees with its report entry, and each video has one more frame than actions. All branches within each checkpoint begin with exactly equal saved physics-state vectors. The local pilot script's SHA-256 matches the report's script identity.

All five reported controls show zero prefix-state error, matching restored policy observations, and matching repeated seeded continuations with zero reported action/state error and identical policy-input hashes. The success totals recomputed from the saved rows are continue 8/15, hold 7/15 and retract 6/15. These are saved task-success labels; the task predicate itself was not recomputed from object geometry locally.

Visual inspection used sampled comparison frames from 15 selected clips: task 4/step 45/repeat 1; task 4/step 75/repeats 1 and 2; task 7/step 35/repeat 0; task 4/step 130/repeat 0. Additional dense frame sampling examined the task-7 placement and task-4 failed extraction. This is not a claim that every moment of all 45 clips was manually watched. Videos are single agent-view recordings; the policy also used a wrist camera that is not saved in these videos.

## 1. Drawer task, checkpoint 45: a rescued continuation

The task is to move the bowl from the cabinet drawer onto the plate. The target starts in the open drawer, with the gripper in the bowl's approach region.

- **Continue, repeat 1:** unsuccessful after 175 remaining steps. The inspected frames show repeated hand motion near the bowl, with no completed extraction/transport.
- **Hold, repeat 1:** successful after 146 steps. The bowl is subsequently lifted from the drawer and transported to the plate.
- **Retract, repeat 1:** successful after 144 steps, with a similar broad extraction/transport sequence.

**Supported interpretation:** interrupting this particular continuation changed the subsequent outcome. The upward motion has no demonstrated rescue advantage over holding in this pair.

**Not established:** the exact finger/rim contact mechanism, whether the original approach would fail reliably, or whether an upward lift is the cause of success. The interventions change subsequent physical state and policy conditioning; this trial does not isolate those effects. The other two policy repeats at this checkpoint failed for all three choices.

## 2. Drawer task, checkpoint 75: interventions spoiled successful continuations

For repeats 1 and 2, continuing succeeds after 91 and 80 remaining steps. The bowl is extracted and carried toward the plate. Holding and retracting both fail after the full 145-step allowance; in inspected frames the bowl remains in the drawer while the hand repeats approach/grasp-region motions.

**Supported interpretation:** the short interruption/upward action can disrupt an execution that would otherwise complete. This is a different response effect from the earlier checkpoint in the same source episode. A visible bowl/hand difficulty is insufficient to decide that this macro should be applied.

**Hypothesis requiring further evidence:** a phase- or contact-sensitive change to the approach/grasp geometry. The current records do not contain named contact events, measured grip success, or object-pose annotations, so the exact cause cannot be asserted.

## 3. Stove task, checkpoint 35: the failed branch reaches the placement stage

Continue succeeds in 92 remaining steps and hold succeeds in 90. Retract fails at the 185-step deadline.

The failed retract branch visibly lifts/transports the bowl into the plate region. It later releases the bowl near/over the plate region and moves the hand away, while the saved task predicate remains false. The executed gripper command changes from its previous sign at action offset 85; the dense inspection includes frames around offsets 80–95 and later frames.

**Supported interpretation:** this failed branch reaches transport/placement rather than remaining unable to grasp the bowl. It cannot be explained simply as 'the upward macro immediately dropped the bowl.'

**Hypothesis requiring further evidence:** placement alignment/support or another unmet goal-predicate condition. This single view makes precise bowl/plate support difficult to judge. It does not establish a collision, slip, unreachable drop, or physical irrecoverability. Inspect named bowl/plate poses, relevant contacts and the exact success predicate before naming a geometric cause.

The successful continue/hold traces also caution against using gripper command alone as proof that an object is or is not held. A command is an input; held-object state requires separate evidence.

## 4. Drawer checkpoint 130: all tested choices unsuccessful

The repeat-0 comparison shows no completed bowl extraction within the 90 remaining steps. The hand continues to move near the drawer/bowl region for continue, hold and retract. All repeats in the report are unsuccessful at this checkpoint.

This is an operational failure under this small action repertoire and deadline. It is not a justified S5 label or proof that a human is necessary. A different approach, deliberate recovery, more informative observations, or another budget has not been tested.

## Numerical details that affect interpretation

The recorded maximum end-effector displacement during the first five macro steps is small:

| Case | Hold | Retract |
| --- | ---: | ---: |
| Task 4, step 45, repeat 1 | 5.51 mm | 10.71 mm |
| Task 4, step 75, repeat 1 | 7.02 mm | 12.00 mm |
| Task 7, step 35, repeat 0 | 4.15 mm | 12.83 mm |

These are maximum Euclidean displacement from the macro's starting end-effector position, not total traveled path or purely vertical distance. 'Hold' is zero commanded pose delta with the previous gripper command, not a frozen simulator state. The retract parameter `0.2` is a normalized action, not 20 cm, and the observed motion here is about a centimeter.

The MP4s are lossy compressed recordings. Their initial decoded frames need not have identical bytes even when the raw policy observation and physics state agree. Use raw observation/state controls for fidelity, not compressed-video byte equality.

## Consequences for the five-status study

1. **Retain always-continue and hold controls.** These clips supply both rescued and harmed continuations. A recovery library must earn its benefit.
2. **Separate approach/extraction and transport/placement failures.** They likely require different responses; an upward command is not a general repair.
3. **Treat phase sensitivity as a hypothesis to test.** The task-4 checkpoints are related, not independent examples establishing generalization.
4. **Do not label S2/S4/S5 from these outcomes.** No re-observation, slow diagnoser or human was evaluated. A failure to finish is not a complete escalation label.
5. **Save both camera views and better event evidence in the next run.** The single saved view cannot tell us what visual ambiguity the policy actually faced.

Candidate response families for the next protocol are an approach/extraction correction with explicit gripper/applicability checks, and a transport/placement correction that verifies object retention and placement outcome. These are hypotheses for development, not frozen implementations or guaranteed improvements. Preserve the existing motion as a control rather than declare it validated recovery.

## Next logging and annotation requirements

- Task instruction, base-task ID, source episode/initial-state ID, checkpoint and absolute/relative control step.
- Both agent-view and wrist images; current/previous gripper commands and measured gripper positions; end-effector pose and velocity.
- The exact response and its duration, applicability result, abort and local verification outcome.
- Offline-only named target/destination poses, relevant contacts and individual task-predicate components where available. These audit labels must not leak into the runtime monitor.
- Explicitly separate observed event, inferred cause, and verified outcome. Retain an unknown/occluded cause label rather than invent precise mechanics.

The next run should be small and diagnostic: confirm a mechanism and response contract on independent initial states, with seed-separated assessment of selected recoveries. A larger repeat of the same blind upward macro is not justified by this review.

## Evidence attachments

- `drawer_rescue_comparison.jpg`: task 4, step 45, repeat 1.
- `drawer_harm_comparison.jpg`: task 4, step 75, repeat 1.
- `stove_placement_comparison.jpg`: task 7, step 35, repeat 0.
- `pilot_artifact_integrity_2026-12-12.json`: technical checks and per-video/trace counts.

All displayed samples are from the original saved videos, with frame offsets labeled. The review adds no new rollouts or physical tests.

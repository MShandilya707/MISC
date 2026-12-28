# UR5 data collection plan (draft, 29 December 2026)

Robot access starts 19 January 2027. Nothing here has been tried on the robot, and the
run counts and times are proposals, not measurements.

## Goal

Show whether the failure detector works on a real arm: does it warn before the time
limit, and how often does it interrupt a good run?

The detector will be **trained again on real runs**. The simulation model will not carry
over (different arm, gripper, cameras, control rate and task).

## Task

One task: pick up one kind of part (for example an e-stop) and put it in the white box,
with your supervisor's policy. Choose the part the policy handles most reliably. If the
policy fails often without any disturbance, the comparison gets muddy.

## Failures

| Name | How to cause it | Matches in simulation | Safety |
|---|---|---|---|
| none | Nothing | none | |
| shifted part | Pause the arm before the grasp, move the part about 6 cm, resume | nudge | Only with the arm paused |
| dropped part | Software opens the gripper while carrying | drop | No hands near the arm; drop from low height |
| moved box | Pause the arm, move the box about 15 cm, resume | goal | Only with the arm paused |

- Vary **when** each failure happens, so the detector cannot learn the timing.
- Do the same pause in some normal runs, so a pause itself is not a clue.
- Remove paused time from the recorded timeline.
- Keep natural failures and label them.

**Failure** = part not in the box within the time limit. Set the limit from undisturbed
successful runs (for example the 95th percentile), before any testing.

## Record at every control step

- Time stamp, joint positions and speeds, tool pose, gripper opening
- The action the policy asked for, and the one actually sent
- Both camera views
- Policy internal features, only if the policy server can give them
- Protective stops and operator stops

Per run: instruction, starting positions of part and box, failure type and time (hidden
from the detector), success or not, session date.

## How many runs

| Stage | Runs | Purpose |
|---|---|---|
| Dry run | 10 | Does logging work, are the disturbances safe |
| Baseline | 20, undisturbed | Success rate and normal duration |
| Training | about 200, mixed | Train the detector and set the threshold |
| Final test | about 80, on a later day with new positions | Reported once |

At an assumed 2 minutes per run including reset, 310 runs is about 10 to 11 hours of
robot time. With fewer runs available, keep the final test and shrink training; with
fewer than about 100 training runs, report a small demonstration only.

## Rules before testing

- The alarm only warns. It does not move or stop the arm.
- Freeze the detector before the final test.
- Report: failures caught, good runs interrupted, warning time against the time limit,
  each with counts.

## Safety

Follow the lab's rules. One person holds the emergency stop for every run, the arm runs
at reduced speed, and nobody reaches into the workspace while it can move.

## Your 1,000 recorded episodes

If they were teleoperated (please confirm), a person moved the arm, not the policy, so
they cannot set the detector's threshold. They may still help to check the logging and
the data format.

## Before 19 January

1. Get one sample episode from your supervisor and see which signals and rates it has.
2. Change the feature code from the 7-joint simulated arm to the 6-joint UR5.
3. Write the logger and test it on the sample.
4. Agree the run budget and the safety procedure.

## To ask your supervisor

1. How many hours on the robot can I have, and who must be present?
2. Which part does the policy handle best, and how often does it succeed?
3. Can software pause the policy and open the gripper?
4. What does the control loop record now, and at what rate?
5. Can the policy server return internal features?
6. May I publish results and images from this robot and data?

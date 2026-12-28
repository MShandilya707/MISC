# Recovery on alarm: rules, written before any run

Written 27 December 2026. Simulation only.

## Question

When the frozen readings detector (`runs/live_model.npz`) raises its alarm, does any simple response save more
runs than it breaks?

## Method

Each run is made as in the detection test (same four conditions and fault settings). At the alarm the simulator
state is saved and each response starts from that same state:

| Name | What it does |
|---|---|
| `continue` | carries on (run twice, to check that it repeats) |
| `hold` | waits 10 steps, then the policy carries on |
| `retry` | opens the gripper, moves toward the starting pose for 40 steps, then the policy carries on |

Runs without an alarm are recorded and left alone.

## Measures

- **Primary:** success within the same 330 steps. For `hold` and `retry`: failures rescued and successes broken,
  compared with `continue` on the same run.
- **Secondary:** success within 480 steps, to show what extra time alone would do.
- Runs where the two `continue` branches differ are reported and left out.

## Data

- Development: starting positions 28-37. Changes to the responses are allowed here.
- Final test: starting positions 38 and above, not to be run until the response is fixed.

## When to carry on with recovery

`retry` must have more rescues minus broken runs than `hold` on the development runs. If it does not, report
that simple retries did not help and do not tune on the final positions.

## Result: simple retry at the alarm (28 December)

Development starts 28-31, 160 runs, frozen live detector, rules in RECOVERY_TEST.md.
39 runs alarmed (4 of them would have succeeded anyway); 1 failure had no alarm.
The two "carry on" branches agreed in all 39.

| Of 39 alarmed runs | Carry on | Pause | Go back and retry |
|---|---|---|---|
| Succeeded by step 330 | 4 | 5 | 5 |
| Failures rescued / successes broken | n/a | 3 / 2 | 2 / 1 |
| Succeeded by step 480 | 7 | 8 | 10 |
| Rescued / broken by step 480 | n/a | 5 / 4 | 5 / 2 |

**Verdict under the pre-written rule: not met.** Retry had to beat pausing on rescued
minus broken; both are +1. Simple retries did not help.

- Nudge: 12 alarms, no success for any response, even by step 480.
- Extra time (secondary measure) is not the main explanation: with 480 steps, 29 of 39
  still fail after a retry.
- Why they still fail has not been examined.
- The final-test starts (38+) have not been used.

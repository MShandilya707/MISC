# What we have found, and what it means for you

As of 27 December 2026. This is the short version. Exact settings and every table are in [FINDINGS.md](FINDINGS.md).

## In one paragraph

Your paper is now about **detecting early that a robot policy is going to fail**. A very simple detector
(logistic regression on the robot's joint, gripper and action readings) raises its alarm about **60 steps
earlier** than just waiting for a time limit, about 3 seconds of simulated time, at about the same rate of
false alarms. It misses a few failures that the time limit catches. Adding camera features or a small
neural network (GRU) has not clearly helped. The comparison with a published method (SAFE) is running now.

## Main result: detection (1,000 runs, 212 failures)

At the setting where about 5 in 100 good runs are interrupted by mistake:

| Detector | New starting positions | Unseen tasks |
|---|---|---|
| Time limit only | 212 of 212 caught, step 240 | 212 of 212, step 240 |
| Logistic, robot readings | 207 caught, step 180 | 209, step 185 |
| Logistic, readings + images | 208 caught, step 175 | 202, step 185 (more false alarms: 9.6%) |
| GRU, readings | 203 caught, step 155 | 208, step 180 (more false alarms: 8.6%) |
| GRU, readings + images | 191 caught, step 155 | 179, step 195 |

"Step" is the typical step at which the alarm fires for a failure it catches. Lower is earlier.

**What it means for you**
- You have a result that holds on tasks the detector never saw.
- It is a trade: earlier warning, but a few missed failures. Say both.
- On an unseen fault where the gripper drops the object, the advantage in timing is not solid when tasks
  are resampled. Don't claim it for that fault.
- The faults are ones we injected. Only 3 of the 212 failures happened without one, so this says nothing
  yet about natural failures.
- The ranges do not account for retraining or for how many detectors were compared.

## Adding the policy's internal features helps

Readings plus features warns **14 steps sooner on new starts** and 26 sooner on an unseen goal move, at about
the same false-alarm rate. On unseen tasks the gain (6 steps) is not solid. Features alone are much worse.
It needs access to the policy's internals. Run live on 80 new runs it caught 17 of 17 failures and
interrupted 3 of 63 good runs. Getting the features took 94 ms typically but up to 579 ms, against 250 ms between
checks, so it is **not reliably real time yet**.

## Final test on fresh positions (the figures to quote)

320 new runs, 75 failures, rules written beforehand ([FINAL_TEST.md](FINAL_TEST.md)).

| Detector | Failures caught | Good runs interrupted | Typical warning step |
|---|---|---|---|
| Readings only (real time) | 73 of 75 | 5.3% | 165 |
| Readings + policy features | 73 of 75 | 5.7% | 160 |

Against a plain time limit (step 240; 75 of 75 caught by construction, 4.9% interrupted; added after the test),
the readings detector warns **57 steps, about 3 seconds, sooner** on average, missing 2 failures.

The combined one warns 10 steps (half a second) sooner on the same runs, but getting its features sometimes
took over a second. **Use the simple one as the real-time detector.** Both raise too many false alarms when the
goal is moved (12% and 16%).

## It runs live (simulation)

On 80 new runs beside the policy, the detector caught **19 of 19 failures** and wrongly interrupted 2 of 61
good runs. Each check took 0.4 ms (slowest 3.3 ms) with 250 ms available.

**What it means for you:** you can say it runs in real time **in simulation**. The sample is small, it only
warns, and it typically warns about 6 seconds after the fault. Nothing has run on the real UR5.

## Comparison with a published method (SAFE-style)

At 5% interruptions, your logistic detector warns **12 steps sooner on new starts and 30 on unseen tasks** than
the better SAFE-style model (MLP), counting a miss as the last step. SAFE-MLP misses fewer failures (for
example 211 against 209 on unseen tasks) but warns later. The SAFE-style LSTM missed most failures.

**What it means for you:** a cheap detector using only robot readings holds its own against one using the
policy's internal features. Call it "SAFE-style", because our threshold rule and settings differ, and expect
reviewers to question the weak LSTM.

## Earlier experiments (recovery), and why we moved on

| Experiment | Result | What it means |
|---|---|---|
| 500 paired cases, early decision point | Always continuing: 424 successes. Always holding still: 435. Best choice every time: 452 | Little room to improve |
| Recoveries "retreat" and "home" | Broke 50 and 44 runs that would have succeeded | Intervening can do real harm |
| Choosing a recovery per case | No clear gain over never intervening (later decision point); 2 cases over always holding (early) | Not a paper result as it stands |
| Predicting failure later in a run | Much easier than at the early point (up to 0.91 on a scale where 0.5 is guessing) | This led to the detection direction |

Recovery is parked, not disproved. The harm figures can support a sentence in the introduction about why
a false alarm matters.

## Things to report honestly in the paper

- **Camera rendering is not perfectly repeatable.** One pixel value off by 1 was enough to change what the
  robot did. We reuse the first images when the state is identical.
- **Re-running the policy does not give exactly the same actions.** For the SAFE comparison, the typical
  difference was 0.0018; 197 of 37,423 queries (0.5%) differed by more than 0.01, the largest by 1.69.
  You chose to accept this and report it.

## Not finished

| Item | State |
|---|---|
| SAFE comparison | **Done (27 December):** see below |
| Multimodal agent (your supervisor's idea) | Not tested. The model could not be downloaded to the server (about 37 KB/s). You are asking your supervisor |
| Related work | Drafted in [paper/related_work.md](paper/related_work.md). Check it against the PDFs |
| Real UR5 | From 19 January. Nothing run on it yet |

**Already done by others, so don't claim it:** a detector combined with a vision-language model (Sentinel),
and testing on unseen tasks (SAFE, FailureSpot). We saw no comparison against a time limit and no testing
on unseen fault types in what was read, but the reading was partial.

## If your supervisor asks today

"A simple probe on proprioception and actions warns about 60 steps earlier than a timeout at a matched
false-alarm rate, on new starting positions and unseen tasks, missing a few failures. Images and a GRU have
not clearly helped. A SAFE-style MLP misses slightly fewer but warns later."

## Recovery pilot: simple retry at the alarm (28 December)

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

## Reworded-instruction test result (29 December)

400 runs (starts 28-37), 104 alarms. On 54 of them the rule changed the instruction.

| 54 changed runs | Carry on | Retry, original | Retry, updated |
|---|---|---|---|
| Success by step 330 | 10 | 13 | 13 |
| Success by step 480 | 22 | 23 | 27 |
| Runs with another object moved >5 cm | 11 | 13 | 16 |
| Clean success by step 330 | 10 | 12 | 13 |

**Verdict under the pre-written rule: not met** (needed 5 more successes than a plain
retry without more disturbance; got 0 more and 3 more disturbed runs). Do not build an
agent that only rewords the instruction.

- The 50 unchanged runs gave the same success counts for both retries, as they should.
- Scope: this tested one wording rule ("next to the <landmark>") with true positions. It
  does not rule out other kinds of agent help.

# Final test: rules fixed before running (27 December 2026)

Written before any run on these positions. Don't change the detectors or these rules after seeing results.

**Runs:** 10 tasks x starting positions 30-37 x 4 conditions (none, nudge, drop, goal move) = 320. Same fault
settings as the training data (drop 80 steps; goal 15 cm after 40 steps; nudge 6 cm). Neither detector was
trained or tuned on these positions.

**Detectors, frozen** (both trained on the 1,000 runs, 5% interruption budget, 3 warnings in a row):

- `runs/live_model.npz`: readings only.
- `runs/live_model_combined.npz`: readings plus 128 policy feature components.

The combined detector runs live. The readings detector is replayed on the same saved runs, which gives the
same alarms as running it live (checked on all 1,000 training runs for the combined code and the readings code).

**Reported for each detector:** failures caught, successful runs interrupted, median alarm step, delay after
the fault.

**Main comparison:** mean alarm step over failed runs, a miss counting as step 330, combined against readings
on the same runs, with a 95% range from resampling whole tasks.

**Also reported:** time per check and time to get features, against 250 ms.

Report whatever comes out, including if the combined detector is no better.

## Result (27 December, run once)

320 runs on starting positions 30-37, 75 failures. `logs/final.log` and `runs/final_test` (server).

| | Failures caught | Successful runs interrupted | Median alarm step | Median steps after fault |
|---|---|---|---|---|
| Combined (live) | 73/75 | 14/245 (5.7%) | 160 | 100 |
| Readings only (same runs, replayed) | 73/75 | 13/245 (5.3%) | 165 | 113 |

**Main comparison:** combined warns 9.9 steps sooner on failed runs (95% by task 4.4 to 17.2).

| Fault | Failures | Combined: caught, false alarms, median step | Readings: caught, false alarms, median step |
|---|---|---|---|
| none | 1 | 1, 1/79, 140 | 1, 1/79, 130 |
| nudge | 28 | 26, 2/52, 145 | 26, 2/52, 163 |
| drop | 23 | 23, 2/57, 185 | 23, 3/57, 190 |
| goal move | 23 | 23, 9/57 (16%), 160 | 23, 7/57 (12%), 155 |

**Timing:** readings check 0.7 ms typical, 2.6 ms worst. Combined: features 93 ms typical, 1153 ms worst; monitor
0.9 ms typical, 94 ms worst; 250 ms available. Policy inference time not included.

The per-fault rows were not part of the main comparison. False alarms under the goal move are well above the
5% target for both detectors. A time limit was not part of this test's comparison.

## Added after the result: a plain time limit

Not part of the rules written beforehand. The limit (step 240) was set on the 1,000 training runs at the same
5% budget, then applied to the same 320 runs. `logs/final_compare.log` (server).

| | Failures caught | Successful runs interrupted | Median alarm step | Median steps after fault |
|---|---|---|---|---|
| Time limit | 75/75 (automatic) | 12/245 (4.9%) | 240 | 179 |
| Readings only | 73/75 | 13/245 (5.3%) | 165 | 113 |
| Combined | 73/75 | 14/245 (5.7%) | 160 | 100 |

Mean steps sooner than the time limit on failed runs (a miss counting as 330): readings 57 (95% by task 16 to
80), combined 67 (32 to 88).

# FYP findings log

Newest results go into the tables below. Last updated: 23 December 2026.

## Where things stand

| Step | Status |
|---|---|
| Policy model runs on the A100 | Done |
| Simulator and cameras run | Done |
| Policy completes clean tasks | Done, 10/10 |
| Replay of saved states | Done, 18/18 |
| Same state gives the same branch | Done on one case: 5/5 after the fix |
| Fault effect seen in video | Task 4: bowl stays in the drawer, arm carries on without it |
| Recovery rescues some failures and breaks some successes | Shown, but few cases |

## Results

| Test | Old machine (RTX 5080) | A100 |
|---|---|---|
| Clean LIBERO-Spatial, 1 trial per task | 10/10 | 10/10, 2 min 28 s |
| Fresh-process replay of recorded actions | 17/17 | 18/18, zero qpos/qvel error |
| Intervention pilot (15 runs each) | continue 8, hold 7, retract 6 | not run |

**Six fault cases** (gripper forced open for 10 steps, 20 steps after first close; run `fault_branch_20261222T171707_191109Z`). All six passed the repeat check.

| Task / initial state | Decision step | Continue | Hold | Retreat |
|---|---|---|---|---|
| 0 / 1 | 70 | success | success | success |
| 0 / 2 | 70 | success | success | success |
| 4 / 1 | 85 | fail | fail | fail |
| 4 / 2 | 75 | fail | fail | fail |
| 7 / 1 | 60 | success | success | success |
| 7 / 2 | 65 | success | success | success |

No rescues and no harms yet. Still to check: that task 4 succeeds without the fault on this server, and what the videos show.

## Full run: six cases, with and without the fault (deadline 330)

All twelve passed the repeat check. Tasks 0, 4 and 7, initial states 1 and 2.

| Successes out of 6 | Continue | Hold | Retreat | Home |
|---|---|---|---|---|
| With fault | 4 | 4 | 4 | 5 |
| Without fault | 6 | 6 | 4 | 4 |

- **Rescue:** `home` rescued 1 faulted episode (task 4, initial state 2).
- **Harm:** `retreat` and `home` each broke 2 clean episodes (both task 4).
- Tasks 0 and 7 succeeded under every choice, so they cannot tell the choices apart.
- An earlier task 4 run (`...173046_775586Z`) summarised 2 rescues for what was probably `home`.
  This run shows 1. Either the arm was misread or outcomes vary between runs: not yet checked.
- `home` was designed after watching task 4, so task 4 is a development case.
- A simple rule on gripper width must be a baseline.

## Sweep: all 10 tasks, with and without the fault (deadline 330)

`~/misc/logs/sweep_20261222.txt` on the server, copy in `runs/`. Tasks 0-9, initial states 1 and 2.
All 46 case runs passed the repeat check.

| Successes out of 20 | Continue | Hold | Retreat | Home |
|---|---|---|---|---|
| With fault | 17 | 16 | 17 | 18 |
| Without fault | 19 | 20 | 16 | 17 |
| Both (40) | 36 | 36 | 33 | 35 |

- **No single recovery beats always continuing.** Choosing matters.
- **Headroom is small:** picking the best choice for every case would give 39/40, against 36/40 for continue.
- With fault: `home` rescued 4/2 and broke nothing. `hold` rescued 9/1 and broke 5/2 and 8/2.
- Without fault: `retreat` broke 3/1, 4/1, 4/2, 6/1. `home` broke 4/1, 4/2, 7/1. All three choices rescued 3/2.
- Task 4, initial state 1 with fault: nothing works.
- Task 4 with fault, three repeats: same result each time for continue and home.
  `retreat` on 4/2 succeeded in the sweep and failed in the repeats, so separate runs can differ.
- The fault only causes 3 failures in 20 episodes. The predictor needs many more: try a harsher fault
  and a second fault type.

## Later, longer drop (2026-12-23, delay 35, duration 30, deadline 330)

`logs/sweep_drop35.txt` on the server; counted from a screenshot. 20 cases, 18 eligible
(1/1 and 3/1 succeeded before the decision point). All eligible cases passed the repeat check.

| Successes out of 18 | Continue | Hold | Retreat | Home |
|---|---|---|---|---|
| Later drop | 16 | 14 | 15 | 16 |

- **Not a stronger fault:** only 2 failures (2/1, 6/2), against 3 of 20 with the earlier drop.
- `home` rescued 2/1 and broke 4/2. `hold` broke 4/1 and 4/2. `retreat` broke 9/1. Nothing fixed 6/2.
- The gripper drop alone will not give enough failures. Next: the missed-grasp fault (`--fault nudge`).

## Missed-grasp sweep (2026-12-23, `--fault nudge`, 6 cm, deadline 330)

`logs/sweep_nudge.txt` on the server; counted from a screenshot. 20 cases, all passed the repeat check.
The clean sweep above is the matched control (same decision timing).

| Successes out of 20 | Continue | Hold | Retreat | Home | Best per case |
|---|---|---|---|---|---|
| Missed grasp | 16 | 13 | 14 | 17 | 19 |
| Clean (from yesterday) | 19 | 20 | 16 | 17 | 20 |
| Both (40) | 35 | 33 | 30 | 34 | 39 |

- **`home` rescued 3 of the 4 failures** (3/1, 5/1, 5/2) and broke 2 successes (3/2, 7/2).
- Always going home is worse than always continuing once clean runs are included (34 vs 35),
  while a perfect chooser would reach 39. Choosing when to intervene matters.
- `home` was designed on task 4 with the gripper drop, so tasks 3 and 5 here were not used to design it.
- Still a small screen: two starts per task, one nudge direction per case. Video of the nudge not yet checked.

## Important finding: rendering noise

- **Symptom:** two "continue" runs from the same saved state differed in 5 of 7 script runs.
- **Where it starts:** the policy input changes first, while the simulator state is still identical.
- **Cause:** in 30 of 299 renders of a frozen scene, one value in the overhead image changed by 1 out of 255. Wrist image and robot readings never changed.
- **Effect:** the difference grew into different actions and movements.
- **Fix:** reuse the first images when the simulator state is bit-identical. Confirmed on task 0, initial state 1: 1 of 5 runs passed before, 5 of 5 after. Other cases not yet checked.
- **For the paper:** report this, say that images are reused, and measure how often success flips from such noise alone. Compare that with the harm rate.

## Server fixes (not yet in the setup script)

| Problem | Fix |
|---|---|
| EGL, OpenGL and GLib libraries missing | conda env `~/misc/egl`, linked into `~/misc/egl-libs` |
| `No module named libero` | `misc_libero.pth` in the simulator's site-packages |
| Server's own PyTorch loaded by mistake | `~/misc/egl.env` removes python3.12 library paths |
| Policy server could not look up its hostname | `~/misc/serve_local.py` |

Before using the simulator: `source ~/misc/egl.env`

## Research direction

- **Question:** choose among recovery actions for a frozen VLA while keeping intervention-caused failures below a set rate.
- **Method idea:** score each response, then calibrate the threshold with conformal risk control.
- **Not new:** rescue-versus-harm scoring (AsyncMixVLA), choosing among responses (ForkCast), harm bounds in general machine learning (Conformal Policy Learning).
- **Possibly new:** the combination for VLA recovery, tested on unseen faults. This rests on short searches only.
- **Target:** IROS 2027 (listed as 1 March, confirm on the official site), RA-L as fallback.

## Real robot

- UR5 from 19 January, Robotiq gripper, wrist camera plus a second view.
- Supervisor agreed to share his policy. About 1,000 episodes collected, mostly successful.
- Still to confirm: policy type, success rate, checkpoint access, permission to publish.

## Waiting on

- Supervisor's reply to the questions.

## Code

- Branch `feat/fault-recovery-branching`, committed locally, not pushed.
- `branch_fault_recovery.py`: fault plus continue, hold and retreat from one state.
- `probe_render_repeat.py`: counts rendering differences.

## Collection: 500 paired cases (24 December 2026)

10 LIBERO-Spatial tasks x starting positions 3-27 x (6 cm missed-grasp nudge, no fault). Deadline 330. 500 completed, 0 ineligible, 0 invalid. Data: `runs/runs/collect_{nudge,clean}/` (not in git).

| Successes | Continue | Hold | Retreat | Home | Best per case |
|---|---|---|---|---|---|
| Nudge (250) | 176 | 189 | 177 | 180 | 203 |
| No fault (250) | 248 | 246 | 214 | 219 | 249 |
| Both (500) | 424 | 435 | 391 | 399 | 452 |

| Over 500, against continue | Hold | Retreat | Home |
|---|---|---|---|
| Rescues | 18 | 17 | 19 |
| Harms | 7 | 50 | 44 |

- Harm is real and large for retreat and home; choosing when to act matters.
- **Caution:** hold (wait 0.5 s) is the best fixed choice and rescues about as often as home. It was meant as the "does almost nothing" comparison, so part of each recovery's rescues may be what any disturbance would give.
- Room above always-hold is modest: 452 vs 435 over both, 203 vs 189 on nudge.
- 47 of 74 nudge failures are not rescued by any recovery. A recovery that goes to the object's new position and regrasps is a candidate (not built or tested).
- The 50% fault share is our choice, not a natural rate.
- Home harms concentrate in task 4 without a fault (14 of 29).

## First failure predictor (24 December 2026)

`failure_predictor.py`, results in `runs/predictor_v1.json`. Predicts "continue will fail" at the decision point. Logistic regression, 5 folds, starting positions never shared between training and test. No images, no simulator state.

| Inputs | AUROC, all 500 | AUROC, nudge only | Best result with hold / home |
|---|---|---|---|
| Task only | 0.71 | 0.74 | 435 / 424 |
| Gripper width rule | 0.45 | 0.39 | 434 / 424 |
| Width + task | 0.75 | 0.77 | 434 / 426 |
| Arm, gripper and action readings | 0.80 | 0.74 | 436 / 427 |

- Never intervene: 424. Always hold: 435.
- Robot readings do not yet beat always holding.
- Within the nudge cases they are no better than knowing the task. The overall gain (0.80 vs 0.75) is mostly from telling nudge from no-fault runs, and its 95% range includes zero (-0.00 to +0.10).
- Next: add what the cameras see. A later decision point may also help (not tested).

## Images and timing (24 December 2026)

pi05 image features (both cameras, decision point and 20 steps before), `runs/predictor_v2_images.json`:

| Inputs | AUROC, all | AUROC, nudge only | Best with hold / home |
|---|---|---|---|
| Images + task | 0.83 | 0.75 | 434 / 420 |
| Images + readings | 0.83 | 0.76 | 435 / 422 |

- Images beat width + task overall (95% gain +0.05 to +0.12) but not within nudge (task only 0.74), and do not improve any intervention.

Predicting later in the same continue run (`later_moment_check.py`, joint and gripper positions plus actions, only runs still going):

| Steps after decision point | Still running | Readings, nudge only | Task only, nudge only |
|---|---|---|---|
| 0 | 500 | 0.73 | 0.74 |
| 20 | 457 | 0.80 | 0.75 |
| 40 | 325 | 0.85 | 0.74 |
| 60 | 228 | 0.89 | 0.75 |

- The decision point was probably too early. Not yet known whether the recoveries still work when started later.
- Next: 20-case pilot with the decision 40 steps later (`--nudge-wait 60`).

### Pilot with the later decision point (nudge, `--nudge-wait 60`, inits 1-2)

18 eligible (2 finished before the decision point), all repeat OK: continue 14, hold 14, retreat 11, home 14, best 17. Rescues: hold 2, retreat 0, home 2 (of 4 continue failures). Harms: hold 2, retreat 3, home 2. Recoveries can still rescue this late; small sample. Next: 500-case collection at this point (`runs/collect_nudge60`, `runs/collect_clean60`).

## Collection at the later decision point (24 December 2026)

`collect_nudge60` / `collect_clean60`, starting positions 3-27. All repeat OK. Ineligible (finished before the decision point): nudge 33, no fault 140, so the no-fault half is mostly slower tasks and totals are not comparable with the first 500.

| Successes | Continue | Hold | Retreat | Home | Best per case |
|---|---|---|---|---|---|
| Nudge (217) | 145 | 143 | 136 | 130 | 166 |
| No fault (110) | 109 | 109 | 89 | 87 | 110 |

Nudge rescues/harms: hold 5/7, retreat 9/18, home 15/30. Unlike the early decision point, holding no longer rescues much, so home's rescues are more than what any disturbance gives.

Failure prediction (`runs/predictor_v3_wait60.json`), AUROC all / nudge only: task only 0.73 / 0.74; width + task 0.81 / 0.79; readings 0.88 / 0.85; images + task 0.91 / 0.88; images + readings 0.91 / 0.87. Images + task over width + task: +0.05 to +0.16 (95%), nudge +0.02 to +0.15.

- **Predicting failure now works. Using it does not yet:** best threshold policy is 258 of 327 (width + task, retreat) against 254 for never intervening and 276 for the best choice per case.
- Likely reason (not tested): "will fail" is not the same as "this recovery will help". Next: predict success for each action and choose among them.

## Per-action predictor (24 December 2026)

`action_selector.py`: predicts success for each of the 4 actions, intervenes only above a margin chosen on training positions. Later decision point, 327 cases, held-out starting positions, `runs/selector_wait60.json`.

- Never intervene 254. Best per case 276.
- Best result 256 (robot readings or width + task, per action): 2 more cases, 95% range 0 to +5. Images + task: 253.
- No clear gain over never intervening or over the failure-threshold baseline, at any harm limit.
- Why is not established. Likely candidates: few rescues to learn from (hold 5, retreat 9, home 16), and recoveries that help too rarely.

Early decision point (500 cases, `runs/selector_wait20.json`): never 424, always hold 435, best per case 452. Best rule: failure threshold on robot readings, 437 (95% gain over never +4 to +21; rescues 17, harms 4), only 2 more than always holding. Per-action best 431. One of many rules compared, so treat the range with caution.

## Step-by-step monitor, version 1 (24 December 2026)

`realtime_monitor.py`, `runs/monitor_v1.json`. Offline replay of the 500 early-collection continue runs (76 fail), checked every 5 steps from step 30. Inputs: task, time, joint/gripper positions, past actions. Alarm after 3 checks above threshold; threshold set on training starting positions; tested on held-out ones. Deadline 330.

| Allowed interruptions | Monitor: caught / interrupted / median alarm step | Plain timeout |
|---|---|---|
| 5% | 75 of 76 / 21 of 424 / 130 | 76 / 23 / 195 |
| 10% | 76 / 42 / 108 | 76 / 41 / 170 |
| 20% | 76 / 85 / 78 | 76 / 79 / 145 |

- At 5%: 49 failures caught by step 150, against 0 for the timeout and 15 for a per-task timeout.
- 74 of 76 failures are nudge runs. Among nudge runs alone it interrupts 19 of 176 successful ones (11%), so it partly detects the nudge itself.
- Tasks seen in training; one fault type; not yet run live. Logistic prediction takes about 0.013 ms (features not timed).
- Not tested: whether any recovery works when started at these alarm times.

## Supervisor's ideas and a first GRU (24 December 2026)

Suggested: focus on detection; GRU over a short history; a multimodal agent (inspired by OpenAI Skydive / the Freefall repo) as context and/or second monitor.

- `gru_monitor.py`, one seed, untuned, readings only, same protocol as version 1. At 5% interruptions: 63 of 76 caught, median step 105, 49 by step 150 (logistic: 75, 130, 49). Not better so far. Vision history not tested (not saved yet).
- Freefall is a screen-control agent for a desktop, not a robot or camera monitor.
- Prior work to read before claiming novelty (from search summaries only): Sentinel arXiv 2410.04640 (fast detector + VLM monitor), FailureSpot 2609.04277 (LSTM/MLP on VLA internals), TRACE 2612.06941, VLA-FAIL 2606.21386.

## Detection collection pilot (25 December 2026)

`collect_detection.py`, 20 runs each (10 tasks, starting positions 1-2). Failures: none 1, nudge 5, drop 2 (delay 20, 30 steps open), goal move 2 (10 cm, delay 20). Fault fired in every run. Drop and goal look too weak; 20 runs is a rough estimate. Next: drop 80 steps; goal 15 cm, delay 40.

## Main detection results (26 December 2026)

Data `runs/detect_main` (server) / `runs/detect_packed.npz`: 1000 runs, 212 failures (none 3, nudge 70, drop 53, goal 86; 24 goal runs ended before the fault). `detect_eval.py`, `runs/detect_eval_v1.json`. Images: pi05 SigLIP features, 2x2, current frame, PCA 32. GRU: one seed, untuned.

At a 5% interruption budget: failures caught / successful test runs actually interrupted / median alarm step.

| Detector | New starting positions | Unseen tasks |
|---|---|---|
| Timeout | 212/212, 4.3%, 240 | 212/212, 4.7%, 240 |
| Logistic readings | 207, 4.3%, 180 | 209, 5.5%, 185 |
| Logistic readings+images | 208, 3.8%, 175 | 202, 9.6%, 185 |
| GRU readings | 203, 4.4%, 155 | 208, 8.6%, 180 |
| GRU readings+images | 191, 5.7%, 155 | 179, 8.2%, 195 |

Unseen fault, logistic readings (timeout in brackets): nudge 71/73, 2.1%, step 155 (73, 1.4%, 240); drop 56/56, 4.7%, 145 (56, 17%, 210); goal 82/89, 3.9%, 198 (89, 2.4%, 235).

- Simple readings probe beats the timeout on unseen faults and tasks, mainly in alarm time (and in false alarms for drop).
- Images and the GRU do not help on unseen tasks or faults; GRU+images is worst. This does not rule out other features or a tuned GRU.
- No uncertainty ranges yet; many models compared; agent not tested.

## Uncertainty ranges for detection (26 December 2026)

Rerun (`runs/detect_eval_v2.json`) reproduced all 105 results of v1. Alarm times are now saved.
95% bootstrap ranges against the plain timeout at the 5% budget, paired on the same runs
(`detect_intervals.py`). "Earlier" is the difference in median alarm step of caught failures.
Ranges cover which cases were tested, not retraining, seeds or threshold choice; no correction
for the number of comparisons.

Logistic regression on robot readings:

| Test | Steps earlier | Range (by start) | Range (by task) | Failures caught | Tasks earlier |
|---|---|---|---|---|---|
| New starts | 60 | 50 to 70 | 25 to 80 | -2.4% | 8 of 10 |
| Unseen tasks | 55 | 45 to 65 | 25 to 70 | -1.4% | 8 of 10 |
| Unseen nudge | 85 | 55 to 105 | 15 to 115 | -2.7% | 8 of 9 |
| Unseen drop | 65 | 40 to 75 | **-20 to 75** | 0% | 4 of 8 |
| Unseen goal move | 38 | 30 to 53 | 20 to 60 | **-7.9%** | 8 of 10 |

- The earlier-alarm result holds for new starts, unseen tasks, nudge and goal move. It is **not
  solid for unseen drop** when tasks are resampled.
- The price is some missed failures (timeout catches all by the deadline).
- GRU on readings alarms earlier still (starts 85, tasks 60) but misses more on new starts
  (-4.2%) and interrupts more good runs on unseen tasks (+3.9%, range 2.1 to 5.7). This
  corrects the earlier "GRU did not help": it is a trade-off.
- GRU with images misses the most (-10% to -23% of failures).

## Re-running the policy on saved inputs does not reproduce actions exactly (26 Dec)

Three runs (67 queries), same seed and saved inputs, new process on the A100. openpi's own
`infer` differs from the saved actions by a median of about 0.0025 per query; 2 of 67 queries
differ by more than 0.01, the worst by 0.49 in the gripper value of an executed action.
Our rewritten sampling loop behaves the same (1 of 67 one at a time, 4 of 67 batched of 16),
so the difference is not from the rewrite. Cause not established. Earlier exact repeats were
all within one server process. The pre-set SAFE feature check (every action within 0.01)
therefore fails; no features have been extracted yet.

Decision (26 Dec, user's): extract one query at a time, reject a run only if its median
difference exceeds 0.01, save every query's difference and report the share over 0.01.

Policy features extracted for all 1000 runs (27 Dec): 37423 queries, shape (37423, 4, 1024).
Median action difference 0.00183; 197 queries (0.53%) over 0.01; largest 1.69.

## Three attempted improvements to the readings detector (27 Dec)

`improve_detect.py`, `runs/improve_detect.json`, same 25 splits, 5% budget. Combination chosen per split on
training runs. Starting positions 3-27 have been looked at many times: treat as development results.

| Test | Current: caught / interrupted / median step | Chosen combination | Mean steps sooner (95%, by task) |
|---|---|---|---|
| New starts | 207/212, 4.3%, 180 | 208, 5.5%, 175 | 7.5 (3.6 to 11.0) |
| Unseen tasks | 209/212, 5.5%, 185 | 210, 5.5%, 178 | 5.0 (0.5 to 8.7) |
| Unseen nudge | 71/73, 2.1%, 155 | 71, 3.0%, 165 | 2.1 (-1.6 to 7.8) |
| Unseen drop | 56/56, 4.7%, 145 | 56, 13.1%, 120 | 24 (6 to 41), but far over budget |
| Unseen goal move | 82/89, 3.9%, 198 | 82, 3.6%, 180 | 6.8 (0.9 to 11.6) |

- Gains are small (5-8 steps, under half a second) except unseen drop, which breaks the false-alarm budget.
- Time-limit backup (3 in a row, 2% of budget): catches every failure (guaranteed, since failure means
  reaching the deadline), at 4.8% interrupted on new starts, but typical warning 195 instead of 180.
  Picked out here after seeing results.
- Command-against-response clues: no clear extra gain.
- The live model is unchanged (3 in a row, no backup).

## SAFE-style comparison (27 Dec)

`safe_eval.py`, `runs/safe_eval.json`, same splits and alarm budget. 5% budget: caught / good runs interrupted / median step.

| Test | Timeout | Logistic readings | SAFE-style MLP | SAFE-style LSTM |
|---|---|---|---|---|
| New starts | 212/212, 4.3%, 240 | 207, 4.3%, 180 | 210, 5.1%, 208 | 74, 7.9%, 80 |
| Unseen tasks | 212/212, 4.7%, 240 | 209, 5.5%, 185 | 211, 3.7%, 215 | 87, 6.2%, 115 |
| Unseen nudge | 73/73, 1.4%, 240 | 71, 2.1%, 155 | 73, 3.0%, 175 | 56, 8.0%, 98 |
| Unseen drop | 56/56, 17%, 210 | 56, 4.7%, 145 | 56, 11%, 185 | 33, 2.9%, 140 |
| Unseen goal move | 89/89, 2.4%, 235 | 82, 3.9%, 198 | 88, 3.9%, 245 | 55, 4.1%, 235 |

Paired on the same runs, counting a miss as step 330, logistic warns sooner than SAFE-MLP by 12 steps on new
starts (95% by task 1 to 25) and 30 on unseen tasks (15 to 47). On unseen faults it is 15 to 32 steps sooner
but the ranges by task include zero. SAFE-MLP misses fewer (goal move: 6.7% more of failures, by start).

Caveats: our version differs from the published one (threshold rule, choice of settings); one seed; faults are
injected. Why the LSTM does badly is not established.

## First live run of the detector (27 Dec)

`run_live.sh` on the A100, `runs/live_new` (server), `logs/live.log`. Beside the policy in simulation, on
starting positions 28-29, not used in training. 80 runs. Warns only; the run is not stopped.

| Fault | Failures caught | Good runs interrupted | Median alarm step | Median steps after fault |
|---|---|---|---|---|
| none | 0 of 0 | 0 of 20 | - | - |
| nudge | 7 of 7 | 0 of 13 | 160 | 122 |
| drop | 4 of 4 | 1 of 16 | 170 | 119 |
| goal move | 8 of 8 | 1 of 12 | 180 | 99 |
| all | 19 of 19 | 2 of 61 (3.3%) | 170 | 118 |

Check time: median 0.43 ms, slowest 3.3 ms, against 250 ms between checks. The goal move never fired in 2
runs. Small sample (19 failures). Positions 28-29 are now seen; keep 30 onwards untouched.

## Readings plus policy features (27 Dec)

`combine_eval.py`, `runs/combine_eval.json`, same splits, 5% budget. Policy features reduced to 32 or 128
principal components fitted on training runs; input set chosen per split on training runs. The readings-only
baseline reproduced the offline alarms exactly. Caught / good runs interrupted / median step.

| Test | Readings only | Chosen (usually readings + 128) | Mean steps sooner (95%, by task) |
|---|---|---|---|
| New starts | 207, 4.3%, 180 | 208, 4.2%, 165 | 14 (9 to 19) |
| Unseen tasks | 209, 5.5%, 185 | 210, 5.2%, 175 | 6 (-2 to 14) |
| Unseen nudge | 71, 2.1%, 155 | 70, 2.8%, 143 | 13 (6 to 23) |
| Unseen drop | 56, 4.7%, 145 | 56, 5.0%, 143 | 4 (-1 to 6) |
| Unseen goal move | 82, 3.9%, 198 | 85, 5.4%, 170 | 26 (20 to 33) |

Policy features alone are much worse (146/212 on new starts). Needs access to the policy's internals. Not run
live: the time to get features from the running policy is not measured.

## Combined detector, first live run (27 Dec)

`run_live_combined.sh`, `runs/live_combined` (server). Replay of all 1000 saved runs through the live code:
0 different alarms. 80 runs on starting positions 28-29.

| | Failures caught | Good runs interrupted | Median alarm step | Median steps after fault |
|---|---|---|---|---|
| Combined | 17 of 17 | 3 of 63 | 165 | 82 |
| Readings only (earlier, separate runs) | 19 of 19 | 2 of 61 | 170 | 118 |

The two rows are different executions (outcomes differ), so this is not a paired comparison.
Feature time on the server: median 94 ms, slowest 579 ms. Monitor: median 0.9 ms, slowest 44 ms. Time between
checks: 250 ms. The policy's own inference time is not included.

## Final test on starting positions 30-37 (27 Dec)

Rules and full results in `FINAL_TEST.md`. 73/75 failures caught by both; combined 5.7% and readings 5.3% of
successful runs interrupted; combined 9.9 steps sooner (95% by task 4.4 to 17.2). Features took up to 1153 ms.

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

## Videos of failed retries (28 December)

`runs/recover_videos/` (laptop): carry on on the left, retry on the right. Seen from
sampled frames of 5 videos; a few examples, not a measured breakdown.

- **The reruns did not reproduce the pilot.** At least 5 of 6 had a different alarm step
  (one raised no alarm, so has no video). Likely the known A100 rendering variation
  between processes; not tested. These videos are examples of failed retries, not the
  pilot's own runs, and single-run rescue counts of 2-3 are within this kind of noise.
- **The instruction no longer describes the scene** (goal task 1, nudge task 0): after
  the first attempt moved things, the retry went for the wrong object. Goal task 2: the
  bowls ended up stacked and the retry could not sort them out.
- **Right object, still failed** (nudge task 4: missed the grasp in the drawer again;
  drop task 4: had the bowl and was heading to the plate when step 480 ran out).

Next idea (not run): retry with a hand-corrected instruction. If that does not rescue
runs, an agent that rewrites instructions is unlikely to either.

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

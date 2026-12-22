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

- Branch `feat/fault-recovery-branching`, **not committed**.
- `branch_fault_recovery.py`: fault plus continue, hold and retreat from one state.
- `probe_render_repeat.py`: counts rendering differences.

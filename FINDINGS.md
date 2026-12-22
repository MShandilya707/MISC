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
| Fault really drops the object | Not checked (watch `trunk.mp4`) |
| Recovery rescues some failures and breaks some successes | Not yet shown (check by 7 January) |

## Results

| Test | Old machine (RTX 5080) | A100 |
|---|---|---|
| Clean LIBERO-Spatial, 1 trial per task | 10/10 | 10/10, 2 min 28 s |
| Fresh-process replay of recorded actions | 17/17 | 18/18, zero qpos/qvel error |
| Intervention pilot (15 runs each) | continue 8, hold 7, retract 6 | not run |

**First fault case** (task 0, initial state 1, decision at step 70): continue, hold and retreat all succeeded. One case, so it says nothing about whether recovery helps.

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

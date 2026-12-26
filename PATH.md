# The path so far, step by step (11 to 27 December 2026)

For each step: why we did it, the script, the result, and what it led to. Plain summary of the results:
[RESULTS_SUMMARY.md](RESULTS_SUMMARY.md). Every table: [FINDINGS.md](FINDINGS.md).

## The short story

1. Built a setup where a robot policy (pi05) does LIBERO tasks and can be replayed exactly.
2. Asked: **when it fails, can we pick a recovery?** Little room to improve, and recoveries often did harm.
3. Asked instead: **can we tell early that it is going to fail?** Yes, somewhat. This is the paper now.
4. Now comparing with a published method (SAFE). Next: the agent idea and the real UR5.

## Phase 1: first setup on the lab PC (11 to 14 December)

| Step | Why | Script | Outcome |
|---|---|---|---|
| Run the policy in simulation | Need a baseline | openpi | 10/10 clean tasks |
| Save and restore a moment | To try different actions from the same state | `checkpoint_audit_v2.py`, `checkpoint_restore_diagnose.py`, `checkpoint_portability_audit.py` | First version drifted; fixed version matched |
| First recovery pilot | Does intervening help? | `recovery_pilot.py` | Continue 8/15, hold 7/15, retract 6/15 |
| Check what counts as success | A "failure" looked like a success | `inspect_pilot_goals.py` | Success needs contact and centres within 3 cm |
| Characterise small motions | Know what "hold" really does | `calibrate_checkpoint_motion.py`, `compare_checkpoint_hold.py` | Sending zero does not mean staying still |
| Look for natural failures | A predictor needs failures | `collect_independent_trunks.py` | 20 of 20 succeeded, so we had to inject faults |
| Novelty review and plan | Supervisor meeting | `novelty_assessment_2026-12-12.md`, `supervisor_december_brief_2026-12-14.md` | The broad pipeline was not new enough |

## Phase 2: moving to the A100 (19 to 22 December)

| Step | Script | Outcome |
|---|---|---|
| Install the policy | `setup_cluster_policy.sh`, `smoke_cluster_policy.py` | Model runs |
| Install the simulator | `setup_cluster_libero.sh` | Rendering works after library and path fixes (listed in FINDINGS.md) |
| Repeat the clean run | openpi | 10/10 |
| Replay saved states | `checkpoint_audit_v2.py` family | 18/18, zero error |

The server has no direct internet. Downloads went through the laptop.
The fixes made by hand are **not all in the setup script yet**, so a new server would need them again.

## Phase 3: recovery (22 to 24 December)

| Step | Why | Script | Outcome |
|---|---|---|---|
| Branch from one state after a fault | Compare continue, hold, retreat, home fairly | `branch_fault_recovery.py` | Works |
| Track down non-repeating runs | Unfair comparisons otherwise | `probe_render_repeat.py` | One pixel off by 1 changed the outcome; images are now reused |
| Small sweeps | Find a fault that causes failures | same | Gripper drop too weak; missed grasp (nudge) better |
| 500 paired cases | Enough data to learn from | same | Continue 424, hold 435, best possible 452 |
| Predict failure | When to intervene | `failure_predictor.py`, `extract_image_features.py` | Weak at the early point |
| Look later in the run | Maybe we decided too early | `later_moment_check.py` | Much easier later (0.89 against 0.73) |
| 500 cases, later point | Test that | `branch_fault_recovery.py --nudge-wait 60` | Prediction up to 0.91 |
| Choose the action | The actual goal | `action_selector.py` | No clear gain. **Recovery parked** |

## Phase 4: detection (24 to 26 December)

| Step | Why | Script | Outcome |
|---|---|---|---|
| Step-by-step alarm | Warn during the run | `realtime_monitor.py` | Alarms well before a time limit |
| Small memory network | Your supervisor's GRU idea | `gru_monitor.py` | Not better on the first try |
| 1,000 runs, three faults | A proper test | `collect_detection.py` | 212 failures |
| Pack with image features | Small file for training | `pack_detection.py` | `detect_packed.npz` |
| Test on new starts, faults, tasks | Does it carry over? | `detect_eval.py` | Simple readings detector about 60 steps earlier |
| Uncertainty ranges | Is the gap real? | `detect_intervals.py` | Holds, except timing on unseen drop |

## Phase 5: now (26 to 27 December)

| Step | Script | State |
|---|---|---|
| Vision-language agent | `agent_pilot.py`, `setup_agent.sh` | **Stuck:** model download too slow. Never run on real model |
| Related work | `paper/related_work.md` | Drafted, needs checking against PDFs |
| SAFE comparison | `extract_policy_features.py`, `safe_eval.py`, `run_safe.sh` | Features done, training running |

## How to run the main results again

On the server, after `cd ~/misc`.

**Start the policy server** (leave it running in one tmux window):

```bash
cd ~/misc/openpi && OPENPI_DATA_HOME="$HOME/misc/cache/openpi" .venv/bin/python ~/misc/code/serve_seeded_policy.py
```

**Prepare the simulator** (second window):

```bash
cd ~/misc; source egl.env; export LIBERO_CONFIG_PATH="$HOME/misc/libero-config" MPLBACKEND=Agg
```

**Collect the 1,000 detection runs** (use a new output folder so the original is not mixed with it):

```bash
openpi/examples/libero/.venv/bin/python code/collect_detection.py --drop-duration 80 --goal-distance 0.15 --goal-delay 40 --inits $(seq 3 27) --output runs/detect_again
```

**Pack them** (stop the policy server first):

```bash
OPENPI_DATA_HOME="$HOME/misc/cache/openpi" openpi/.venv/bin/python code/pack_detection.py runs/detect_again --output runs/detect_again.npz
```

**SAFE comparison** (on the original data):

```bash
bash code/run_safe.sh
```

On the laptop, from the project folder (PowerShell):

```powershell
python detect_eval.py runs/detect_packed.npz --output runs/detect_eval_again.json
```

```powershell
python detect_intervals.py runs/detect_eval_v2.alarms.json
```

```powershell
python -m unittest discover -s tests
```

The paired recovery collections used `branch_fault_recovery.py` with `--tasks 0 ... 9 --inits 3 ... 27
--deadline 330 --seed 7 --no-videos`, plus:

| Folder | Extra settings |
|---|---|
| `collect_nudge` | `--fault nudge` |
| `collect_clean` | `--fault drop --duration 0` |
| `collect_nudge60` | `--fault nudge --nudge-wait 60` |
| `collect_clean60` | `--fault drop --delay 60 --duration 0` |

## What would be lost if something failed

| Item | Where | Copies |
|---|---|---|
| Code up to the uncertainty ranges | git, pushed to GitHub | 2 |
| SAFE, agent, related work, these summaries | laptop, **not committed** | 1 (some files also on the server) |
| Raw detection runs with images | server `runs/detect_main` only | **1** |
| Policy features | server `runs/policy_features.npz` only | **1** |
| Packed detection data | server and laptop | 2 |

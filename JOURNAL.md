# Project journal

One entry per working day: plan, what was done, result, what changed. **Add new entries at the bottom of
"Entries"** and update "Plan from here". Built on 27 December from the progress notes, git history, the
findings log and our chats. Dates are Singapore/China time, so they can differ by a day from server
timestamps. No record was found for 15 to 18 December or 21 December.

## Entries

### 11–12 December
- **Plan:** predict failure and choose a recovery; full draft by 10 January, submit 1 March.
- **Done:** set up the lab PC; ran pi05 in LIBERO; built save and restore; ran a first recovery pilot.
- **Results:** clean tasks 10/10. Pilot: continue 8/15, hold 7/15, retract 6/15. The first restore method drifted.
- **Changed:** restore method fixed. The broad idea was judged not new enough and needed narrowing.

### 13 December
- **Plan:** find natural failures to learn from.
- **Done:** ran more clean episodes on tasks 4 and 7.
- **Results:** 20 of 20 succeeded.
- **Changed:** stopped looking for natural failures; planned injected faults.

### 14 December
- **Plan:** supervisor brief.
- **Done:** brief written (`supervisor_december_brief_2026-12-14.md`, drafted on the 12th).

### 19–20 December
- **Plan:** move to the A100.
- **Done:** installed the policy environment through a tunnel from the laptop.
- **Results:** model runs, same output for the same input and seed. Simulator not yet installed.
- **Changed:** compute moved to an A100 (not the two A800s discussed earlier).

### 22 December
- **Plan:** get the simulator working and test recoveries.
- **Done:** fixed rendering; clean tasks; replay check; first fault cases.
- **Results:** clean 10/10, replay 18/18. Six fault cases: no rescues and no harms.
- **Changed:** added a "return to start" recovery and a longer deadline.

### 23 December
- **Plan:** find a fault that causes enough failures.
- **Done:** sweeps over all 10 tasks; tracked down why repeats differed.
- **Results:** one pixel off by 1 could change the outcome. Gripper drop caused few failures; missed grasp more.
- **Changed:** reuse images for identical states; switched to the missed-grasp fault.

### 24 December
- **Plan:** learn when to intervene and what to do.
- **Done:** 500 paired cases at an early decision point and 500 cases at a later one; failure predictors;
  action selector; step-by-step monitor. Supervisor sent ideas: focus on detection, a GRU, an agent.
- **Results:** prediction improved sharply later in a run (up to 0.91). Choosing a recovery gave no clear gain.
  The monitor warned well before a time limit. A first GRU was not better.
- **Changed:** **the biggest change so far: recovery parked, the paper is now about early failure detection.**

### 25 December
- **Plan:** collect a proper detection dataset.
- **Done:** pilot of 20 runs per fault setting.
- **Results:** the drop and goal-move faults were too weak.
- **Changed:** longer drop (80 steps), larger and later goal move (15 cm, delay 40).

### 26 December
- **Plan:** main detection test, then an agent and a published baseline.
- **Done:** 1,000 runs; three-way test; uncertainty ranges; pushed code to GitHub; tried to download an agent
  model; read related papers; wrote the SAFE comparison.
- **Results:** 212 failures. A simple detector warns about 60 steps earlier than a time limit and misses a few
  failures. Model download about 37 KB/s. Re-running the policy does not give exactly the same actions.
- **Changed:** agent paused until the model can get to the server. For SAFE, you chose to accept near-matching
  actions and report the differences.

### 27 December
- **Plan:** finish the SAFE comparison; get the records in order.
- **Done:** policy features extracted for all 1,000 runs; fixed a missing library; training started.
  Wrote `RESULTS_SUMMARY.md`, `PATH.md` and this journal.
- **Results:** 197 of 37,423 queries (0.5%) differ by more than 0.01. SAFE results not in yet.
- **Later:** you asked for a real-time detector as a minimum. Built `live_detect.py` (runs beside the policy,
  records timing and delay after the fault). Replaying all 1,000 saved runs through it gives the same alarm
  step as the offline detector in every case. Not yet run live on the server.
- **Tried three improvements:** small gains only (warnings 5 to 8 steps sooner). A time-limit backup catches
  every failure but warns later. The live detector is unchanged.
- **SAFE finished:** the logistic detector warns sooner than the SAFE-style MLP (12 steps on new starts, 30 on
  unseen tasks); the MLP misses slightly fewer; the SAFE-style LSTM misses most. Live pilot not yet started then.
- **Live pilot:** 19 of 19 failures caught, 2 of 61 good runs interrupted, 0.4 ms per check. The detector now
  runs in real time in simulation.
- **Readings plus policy features:** 14 steps sooner on new starts, 26 on unseen goal move; not solid on unseen
  tasks. Not yet run live.
- **Combined detector live:** 17 of 17 caught, 3 of 63 good runs interrupted. Features take 94 ms typically,
  579 ms at worst: not reliably real time.
- **Final test (320 fresh runs):** both detectors caught 73 of 75 failures at about 5% false alarms; combined
  warns 10 steps sooner but is not reliably real time. Positions 30-37 are now used.
- **Time limit added to the final test:** readings detector warns 57 steps sooner on average, combined 67, at
  similar false alarms, missing 2 of 75.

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

## Plan from here

| When | What | State |
|---|---|---|
| 27 December | SAFE compared with time limit and logistic detector | Done |
| Next | Check related work against the PDFs; start the introduction | Not started |
| Waiting | Supervisor: how to get the agent model onto the server | You are asking |
| 12–18 January | Agent comparison (if the model is available); UR5 rehearsal | Planned |
| From 19 January | UR5 with your supervisor's policy, detector raising alarms only | Planned |
| 1 February | Decide: IROS 2027 or RA-L | |
| 1 March | IROS deadline as found (confirm on the official site) | |

Target: about 70% of the project done by the end of January. Acceptance cannot be promised.

## Entry template

```
### <date>
- **Plan:**
- **Done:**
- **Results:**
- **Changed:**
```

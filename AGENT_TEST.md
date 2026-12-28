# Agent test (rules written 29 December, before the model has answered anything)

**Question (from the supervisor).** What does a multimodal agent add to the fast
detector: as a checker of its alarms, as a second independent monitor, or both?

**Setup.** Offline, on saved runs. The fast detector is the frozen readings detector.
The agent (Qwen3.8-27B) sees only past camera frames and the instruction, never the
fault or the outcome. It is asked every 30 steps from step 60, and at the detector's
alarm step. Its prompt is the one already in `agent_pilot.py`.

**Roles**
| Role | When it alarms |
|---|---|
| detector | The fast detector alone |
| checker | The detector alarms and the agent agrees. If it disagrees, the agent keeps watching and may alarm later |
| monitor | The detector **or** the agent, whichever is first |
| both | The checked detector or the agent, whichever is first |

**Agent delay counts.** Each agent alarm is moved later by the time the answer took
(20 steps per second). An alarm at or after step 330 counts as none.

**Choosing the agreement levels** (development only: `runs/live_new`, 80 runs, starts
28-29). Checker: the level that removes most false alarms while losing at most 1 caught
failure (ties: fewer failures lost, then the lower level). Monitor: the lowest level that interrupts at most 1 more good run than the
detector. Then frozen.

**Evaluation** (`runs/final_test`, 320 runs, starts 30-37). The agent has never seen
them; the detector comparisons already used them.

**Decision**
- Checker is useful if it removes at least a third of false alarms and loses at most 2
  caught failures.
- Monitor is useful if failures are warned at least 10 steps sooner on average and good
  runs interrupted rise by no more than 1 percentage point.

**Not tested here:** the agent's answers as an input to the detector. That needs answers
on all 1,000 training runs; only worth it if a role above is useful.

**Time limits.** Model on the server by 5 January, or drop the agent for now. Result by
12 January, then UR5 preparation takes priority.

**Known prior work.** Sentinel already combines a fast detector with a vision-language
model, so the combination alone is not new.

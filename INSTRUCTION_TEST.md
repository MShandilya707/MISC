# Reworded-instruction test (rules written 28 December, before any run)

**Question.** After moving things, the task's description ("the bowl next to the
ramekin") can stop being true. Does a retry work better if the instruction is updated
to say where the target bowl is now?

**This is an upper bound, not a method.** The new wording comes from the simulator's
true object positions. A real robot would have to work it out from its cameras.

**Setup.** Frozen live detector. Starting positions 28-37 (400 runs); 38 and above stay
unused. At the alarm, from the same saved state: carry on; retry with the original
instruction; retry with the updated one. Both retries open the gripper and return to
the start pose, so they differ only in the words.

**Wording rule** (applied once, at the first policy query after returning to start):
- Target bowl within 5 cm sideways and 3 cm height of where it started: keep the original.
- Otherwise pick the landmark (plate, ramekin, cookie box) that is within 20 cm of the
  target and at least 5 cm nearer to it than to the other bowl, with the largest such
  difference: "pick up the black bowl next to the <landmark> and place it on the plate".
- No landmark qualifies: keep the original.

**Measure.** Success by step 330, on alarmed runs whose instruction changed. Also
reported: success by step 480, and the other alarmed runs.

**Harm (added before any run).** For each response, how far every movable object other
than the target moved between the alarm and step 330 (or the end, if earlier). An object
moved more than 5 cm counts the run as *disturbed*. A *clean success* is a success with
nothing disturbed. Stopping at the alarm would disturb nothing and rescue nothing.
Drawers and other furniture are not measured. A scripted disturbance that happens after
the alarm counts too, equally for all three responses.

**Decision.** Worth building an agent only if the updated instruction succeeds in at
least 5 more of those runs than the plain retry, without disturbing more runs. Smaller gaps are within chance.

## Result (29 December)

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

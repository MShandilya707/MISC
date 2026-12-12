# Five operating statuses for failure prediction and recovery

12 December 2026, Asia/Singapore. Accepted five-status vocabulary grounded in `Mayank-Idea.md`, read in full during this session. Quantitative boundaries and response protocols remain under development.

Mayank has clarified the intended scope: four or five statuses spanning autonomous continuation through human intervention. Mayank has accepted the five distinctions below. The names define the working architecture; operational thresholds and response implementations require validation. They replace the earlier binary choice between timeout forecasting and a particular physical event, and restore human intervention to the system scope.

## The five accepted operating statuses

| ID | Status | What the monitor believes | Response |
| --- | --- | --- | --- |
| S1 | On track | Continuing is justified by the available evidence; no intervention currently offers a justified improvement | Continue the frozen policy and monitor |
| S2 | Uncertain / needs evidence | Available observations do not support a reliable choice; a bounded information-gathering step is feasible | Re-observe or obtain additional context, then reassess |
| S3 | Locally recoverable | Evidence supports a known bounded correction that is expected to improve completion over continuing | Execute the validated local recovery and resume the frozen policy |
| S4 | Needs deliberate autonomous recovery | Evidence is sufficient to justify further autonomous diagnosis/strategy selection; a fast local correction is not adequately supported | Hold or follow the declared waiting behavior while a slow diagnoser chooses among bounded permitted strategies, then execute and verify |
| S5 | Needs human assistance | No available autonomous response is sufficiently justified within the stated time/risk constraints, or a declared operating limit requires escalation | Enter the defined handoff behavior, request help, and record the human response/outcome |

S1 means justified continuation under the experimental rules, not a mathematical safety certificate. S2 is an information deficit; S4 is a capability/planning deficit. If additional sensing would take too long or is unlikely to help, the robot need not enter S2 before escalating. If no permitted deliberate recovery is supported, it need not enter S4 before requesting help.

## How this relates to the source idea

The original file explicitly includes `continue`, `recover_k`, `re-observe`, `ask-human`, and `abandon`, together with a fast monitor, slow diagnoser, recovery evaluator, and outcome verification. This proposal divides autonomous recovery into fast local correction and deliberate strategy selection to make five operating statuses between the two requested anchors.

`abandon` is retained as a task disposition, rather than forced into the middle of the autonomy ladder. After an operational loss, an operator might reset the scene or assist with the next attempt; that does not mean the original task was recovered. A successful human takeover, an operator reset, an abandoned attempt, and a completed autonomous recovery require different labels.

## An escalation spectrum, not a mandatory sequence

The spectrum describes increasing supervision/computation/assistance requirements. It does not assert a single scalar physical-danger ordering. Uncertainty and urgency are different quantities; a visibly severe but easily recoverable deviation can differ from an apparently mild but poorly understood one.

- S1 may jump directly to S3 or S5.
- S2 may return to S1 after new evidence, or move to S3/S4/S5.
- S3 or S4 returns to S1 only after checking the recovery outcome. Apparent motion progress alone is not verification.
- S5 is entered before autonomous recovery becomes impossible where the available evidence supports timely escalation; it is not defined as proof of irreversibility.
- A protective stop/constraint override operates independently of all five statuses. Its implementation and consequences are part of the declared robot control interface.

The expanded experiment will declare both physical-step and elapsed-time budgets after response-time pilots. The earlier 220-step Spatial benchmark remains a reference; if a longer supervision horizon is needed, all comparators receive it. No response, including a human, receives free waiting time or a reset clock.

Every response consumes its declared time. Repeated sensing, diagnosis, and retries must have limits so that an agent cannot remain indefinitely in an intermediate status.

## Predict evidence, then derive a decision

Do not begin by assigning five arbitrary risk thresholds and training a five-way classifier on our own rules. First estimate or measure:

1. Nominal failure risk if the frozen policy continues.
2. Expected completion after each permitted recovery, compared with continuation.
3. Predictive uncertainty and observation sufficiency.
4. Remaining deadline and response/diagnosis duration.
5. Declared physical constraints, strategy applicability, and human availability/delay.

The operating status summarizes the justified response under that evidence. Failure type (missed grasp, slip, contact trap, stall) is a separate annotation: one failure type can require different responses at different points in an episode.

The event record should separate `task_outcome`, `precursor_or_failure_type`, `operating_status`, `chosen_response`, `response_duration`, `predicted_values`, `uncertainty`, and `verified_response_outcome`. This avoids equating an error with final failure or an escalation with success.

## Experimental implementation and honest claims

The full five-status system is the target architecture. Implementing it is staged:

1. Define all statuses and time/observation/action semantics now. Inspect the pilot videos before freezing local recovery strategies.
2. Use the validated simulator harness to measure continuation, bounded corrections, and strategy selection. Define re-observation as an actual information-gathering protocol; a static pause is only the hold control unless it supplies and uses new information.
3. Prototype S4 with a slow diagnoser selecting from a fixed strategy library. Open-ended robot-code generation and training an entirely new action policy are not required to test the escalation framework.
4. Log S5 as a human request in simulation until an explicit operator or proxy protocol is available. Do not credit a request with successful rescue or silently replace the human with a perfect simulator reset.
5. Evaluate human takeover with measured delay, action scope, burden, and outcomes when the operator/hardware protocol is ready. Report which statuses have been implemented and which have been validated.

Teacher–student learning can compress useful, verified slow decisions into faster runtime decisions. Its value must be measured against direct outcome supervision. It is not necessary to assume that a large diagnoser is right.

## What remains to decide

The source idea provides an action vocabulary, not a fully labeled five-status dataset. We still need task-outcome definitions, failure/precursor annotation rules, recovery applicability criteria, an effective observation action, the slow diagnoser's permitted choices and time limit, and a human intervention protocol. The five names themselves are not a novelty claim; the contribution must concern how these decisions are predicted, selected, and verified.

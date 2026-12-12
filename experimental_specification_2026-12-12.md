# Experimental specification — five-status supervision

Version 2 — 12 December 2026, Asia/Singapore. The five operating distinctions are accepted by Mayank; quantitative boundaries and response implementations remain to be validated.

Day 2 elaboration: `failure_and_response_contracts_2026-12-12.md` specifies endpoint/precursor distinctions, response-relative recoverability, concrete candidate procedures, fixed-tail labels, admissible runtime verification, timing and falsification gates. Its physical response parameters remain conditional on calibration and opportunity tests.

**Question:** Can failure prediction identify whether execution needs better evidence, a local correction, deliberate strategy selection, or human help, and choose useful assistance earlier and more efficiently than matched risk-based escalation?

| Status | Meaning | Executable response | Required evidence |
| --- | --- | --- | --- |
| S1 — On track | Continuing is justified | Continue frozen pi0.5 | Competitive completion without unnecessary intervention |
| S2 — Uncertain | A decision needs better observations | Bounded evidence acquisition and frozen reassessment routine | Benefit from using new information beyond a matched pause/motion |
| S3 — Locally recoverable | A known correction is supported | One of two bounded local strategies, verification, resume | Repeatable rescue/harm comparison against continue/hold |
| S4 — Deliberate recovery | Fast correction is inadequate, but autonomous diagnosis may help | Slow diagnoser chooses a permitted strategy; execute and verify | Better choices after charging context, compute and waiting time |
| S5 — Human assistance | Autonomous responses are not sufficiently justified or exceed operating limits | Defined request, handoff, bounded takeover and possible resumption | Actual response delay, operator effort, success/failure and reset records |

The statuses summarize response requirements, not five danger thresholds or unique physical truths. S2 is an evidence deficit; S4 is a diagnosis/strategy deficit. The system can skip levels. Protective stopping is independent; abandon/reset are separate outcomes. Human assistance is not a guaranteed rescue.

**Prediction and labels:** forecast failure under frozen-policy continuation and estimate improvement from each permitted response. Keep intermediate error/precursor type, episode outcome, operating status, chosen response, and verified response outcome distinct. Proposed task endpoint: completion by the declared deadline, with separately defined terminal loss/constraint events. Do not infer physical irrecoverability from a finite set of failed trials.

**Response value:** `q_r(h,B) = P(completion | response protocol r, fixed downstream routine, remaining budgets B)`. The main selection signal is benefit over continuation, informed by uncertainty, applicability, resource cost and human availability. If human data are insufficient, use a disclosed development-tuned handoff rule rather than a fabricated learned human-success estimate.

**Numerical outputs:** estimate completion under continue, acquire-evidence plus reassessment, each local macro, diagnosis plus its selected response, and a measured human protocol where data permit. Failure risk is one minus continuation success. Status follows the preferred feasible response, using uncertainty and declared resource costs; it is not a risk-score band. Costs and toy probabilities discussed in chat remain illustrative. Retain branch success/trial counts, validate uncertainty, and avoid counting deadline time twice.

**Clock contract:** retain the pilot's 220-step Spatial test as an autonomous reference. Before full-system testing, measure response times and freeze a shared physical-step budget plus elapsed-time deadline. If the supervision study needs a longer horizon, give it to every comparator and label it as a modified benchmark. Physical waiting consumes steps, sensing/diagnosis/human delay consumes elapsed time, and no response resets either clock. Specify delayed-execution behavior; sleeping a paused simulator is not a physical latency test.

**Inputs and target platform:** frozen `pi05_libero`, LIBERO Spatial first and Goal next. Deployment uses current/past RGB, instruction, proprioception, policy features/actions, remaining budgets and response availability. Rich simulation state constructs labels only. Re-audit observation-corruption RNG, snapshots and action equality when adding sensing or features.

**Conditions and splits:** nominal controls, evidence-limited and physically recovery-limited situations, plus natural failures. Fix explicit initial-state indices, severity, timing and seeds. Initial-state variation and policy sampling are different. Keep all branches/windows from an episode together; reserve monitor-unseen tasks and disturbance configurations before training.

**Comparisons:** always continue; tuned fixed escalation; matched risk/uncertainty escalation including human help; slow diagnosis whenever flagged; direct response-value learner; proposed method. Share admissible information, response library and budgets. Use independent seeds to confirm development-selected responses. Start with caps of one acquisition, one slow-diagnosis call, one autonomous physical recovery total, and one human handoff per episode.

**Paper evidence:** completion versus human active time/request rate and slow-diagnosis cost; clean-task degradation; prediction/calibration/false alarms; S2 information-use benefit, S3 rescue/harm, S4 diagnosis value, and S5 actual human outcomes. Report task/episode-grouped uncertainty. Fewer human requests without preserved completion is not a benefit claim.

**Novelty and next decision:** the five labels, an LSTM, branching, and teacher/student training are established ingredients. Specify the actual learned escalation mechanism and falsifier against the closest work by 14 December. First review clips and test whether evidence acquisition, local repair and deliberate diagnosis have distinct useful effects; then collect response-value data. Optional distillation must beat the same student directly trained on the same verified outcomes.

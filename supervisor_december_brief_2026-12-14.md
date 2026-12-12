# December research plan: failure prediction and recovery selection

**Prepared by:** Mayank

**Prepared:** 12 December 2026, for supervisor discussion by 14 December 2026

**Planning period:** 12–31 December 2026

**Status:** Updated discussion draft, 12 December. Infrastructure and small controller audits are working; failure/recovery opportunities and a distinct methodological contribution remain unestablished.

**Novelty decision, Day 2:** The broad pipeline is not sufficiently differentiated for a methodological novelty claim. A targeted review and recommended narrower question are recorded in `novelty_assessment_2026-12-12.md`. Large-scale generation/training should wait for this decision; the five-status operating scope is retained.

## Purpose and requested feedback

I propose to develop a runtime supervision layer around a frozen vision–language–action policy that predicts task failure and chooses an appropriate response: continue, obtain more evidence, perform a local correction, invoke deliberate autonomous recovery, or request human assistance.

The focused research question is: **Can a monitor predict both failure under continuation and the benefit/downside of available interventions, then choose recovery or abstention that improves completion at a comparable assistance burden?** The five response categories define the operating interface; they are not themselves the claimed contribution.

During December I will define and test these responses, collect verified outcome data, and produce a first predictor and development comparison. My longer-term objective is a defensible journal submission in March 2027, with physical validation beginning after UR5 access becomes available in mid-January. Submission is the planning target; acceptance timing is outside the project’s control.

I seek feedback on the contribution relative to the closest work, the bounded December scope, the most important comparisons, and arrangements for university GPU and January robot access.

## Proposed supervision framework

| Operating status | Interpretation | Response |
| --- | --- | --- |
| **S1: On track** | Continuing is justified by available evidence | Continue the frozen policy and monitor |
| **S2: Uncertain / needs evidence** | Observations are insufficient for a reliable decision | Acquire additional admissible observations and reassess |
| **S3: Locally recoverable** | A known bounded correction is expected to help | Execute a local recovery, verify its result, and resume |
| **S4: Needs deliberate recovery** | Fast correction is insufficiently supported, but autonomous diagnosis/strategy selection may help | Invoke a slow diagnoser that selects among permitted recovery strategies |
| **S5: Needs human assistance** | Available autonomous responses are insufficiently reliable or exceed operating limits | Enter a defined handoff behavior and request operator assistance |

These are supervision requirements, not five bands on one risk score. S2 concerns missing evidence; S4 concerns interpretation or recovery selection. The system may skip levels. Protective stopping operates independently, while abandonment and reset are recorded as separate outcomes. Human assistance is not assumed to guarantee success.

### Failure and recoverability definitions

The primary task outcome is the unmodified benchmark success predicate becoming true before the shared physical-step and elapsed-time budgets expire. A missed grasp, slip or unsuccessful placement is an intermediate event that may still be recovered. Infrastructure failures are recorded separately and method-triggered execution faults are reported rather than silently discarded.

Recoverability is defined relative to a specified response and the remaining budgets. Failed continuation does not establish irrecoverability; several unsuccessful autonomous branches do not prove that only a human could recover. S5 therefore means that our declared escalation rule requests a human, not that physical impossibility has been established. Runtime verification uses admissible observations; privileged simulator predicates and contacts are reserved for offline outcome auditing.

### Response implementations to validate

The first evidence-acquisition proposal is a wrist-camera viewing motion with fresh images and a fixed reassessment routine; it has not yet been calibrated or shown to help. Its benefit will be compared with matched waiting/motion and with withholding the newly acquired information from the reassessor. The first local-recovery candidates target unsuccessful approach/extraction and incorrect placement approach. Exact predicates and short controller behavior have now been inspected, but the corrections and runtime applicability rules remain unvalidated. The tested fixed-anchor pose controller improves drift in some states and fails a displacement limit in another; it is an experimental wait candidate, not a universal pause or recovery skill. Neither a hold nor a duplicated camera image counts as information acquisition.

The slow diagnoser will select from the same permitted correction library as the fast route, with structured outputs and explicit timeout/abstention. The operator route will record availability, response delay, bounded takeover, return to autonomy, and actual outcome. Initial episode caps are one observation acquisition, one slow call, one autonomous physical correction total and one human handoff. Detailed definitions and validation gates are in `failure_and_response_contracts_2026-12-12.md`.

### Numerical formulation

For observation history `h`, remaining budgets `B`, and a specified response protocol `r`, the model estimates:

`q_r(h, B) = P(task completion before the deadline | response r and its declared continuation)`

Outputs cover continuation, evidence acquisition plus reassessment, each local recovery, and deliberate diagnosis plus its selected response. Nominal failure probability is `1 − q_continue`; response benefit is `q_r − q_continue`. Uncertainty, applicability, measured response duration, and resource costs inform selection. A learned human-value estimate will only be used if actual operator data support it; otherwise S5 will use a disclosed, development-tuned escalation rule.

Outcome labels come from executed continuations from saved simulation checkpoints. Success counts and trial counts will both be retained. The frozen base policy will not be updated in the primary study. A compact temporal model is the starting implementation; teacher–student distillation is optional and must outperform direct supervision from the same verified outcomes.

## Current progress and evidence limits

The platform is frozen `pi05_libero` with LIBERO/MuJoCo. GPU inference, both camera views and the evaluation loop work. Code, protocols and reviewed small manifests are in [MISC](https://github.com/MShandilya707/MISC); raw artifacts and model/data storage remain separate. Source hashes and Git identity connect the latest hold test to its execution code.

| Check | Verified evidence | Limit |
| --- | --- | --- |
| Clean execution smoke test | 10/10 Spatial tasks, one trial per task | Integration check, not a benchmark success estimate |
| Corrected restoration and same-host fresh-process replay | 17/17 selected continuations match in each audit | Selected source states; cross-machine fidelity untested |
| First intervention pilot | Continue 8/15, zero-delta hold 7/15, upward retract 6/15; hold rescued one pair and harmed two, retract rescued one and harmed three | Five correlated checkpoints with three policy seeds; no efficacy or calibrated risk claim |
| Fresh nominal development states | Four successful episodes on tasks 4 and 7, initial-state IDs 1 and 2; all eight checkpoint controls pass | Clean controls, not demonstrated rescue opportunities |
| Short motion calibration | 24 cells, two repetitions each; all saved numeric arrays reproduce exactly | Zero pose delta still moves 2.2-16.9 mm; not a stationary hold |
| Fixed-anchor candidate | 16 cells, two repetitions each; all arrays reproduce exactly; matched-duration translation improves at 7/8 checkpoints and orientation at 5/8 | Still reaches the displacement stop once; only up to 0.25 simulated seconds, with state/contact-dependent effects |

The object-on-plate benchmark predicate was checked against installed source: contact, centre-height ordering and horizontal centre distance below 30 mm are required. It does not explicitly require gripper release or stable dwell. One failed placement had contact but exceeded the horizontal boundary; this is different from an off-table drop. Keep official success unchanged and report release/stability diagnostics separately.

All 32 hold-test numeric traces, 64 videos and eight nominal replay controls have been independently checked. The practical decision is to freeze the current hold candidate, stop expanding controller tuning, and return to the failure/recovery question. No trained predictor, validated five-status controller, autonomous rescue strategy or physical-arm result is claimed.

The next bounded screen is fixed in advance: 16 nominal episodes on development tasks 4 and 7, initial-state IDs 3-10, unchanged policy/seed schedule and 220-step deadline, with up to 32 checkpoints. Retain every outcome. If there are no natural failures, define a separate controlled-stress protocol rather than searching more nominal seeds until failures appear. This screen is pending GPU availability and is not a training set or held-out result.

## Contribution and closest prior work

**Working emphasis: intervention reliability, including benefit, downside and abstention.** Failure risk alone cannot determine whether a particular correction will help. However, learning response values or adding a harm threshold is already established; the proposed multi-head monitor is a baseline implementation, not a new algorithm.

The closest methodological overlaps must be faced directly:

| Prior work | Relevant established capability | Consequence for this project |
| --- | --- | --- |
| [RESCUE](https://arxiv.org/html/2610.13516v1) | Restored-state counterfactual interventions and response-relative recoverability/value | Branching and learning that interventions can harm are insufficient differentiation |
| [ForkCast](https://arxiv.org/html/2610.18650v1) | Compares frozen-policy continuation, re-observation and replanning using predicted futures | Multiple response choices and counterfactual scoring are insufficient differentiation |
| [CheckVLA](https://arxiv.org/html/2607.26789v2) | Action-conditioned verification, calibrated unnecessary-first-intervention triggering and latency-aware repair | Neither latency accounting nor an alarm threshold is a new contribution |
| [GUARD](https://arxiv.org/html/2611.23886v1) | Outcome-based gating and held-out harm control for frozen multimodal output corrections | A harm gate alone is insufficient; its static-prediction guarantee cannot simply be transferred to closed-loop robot trajectories |

Verified recovery learning, selective reasoning and budget-aware human assistance also have direct precedents, recorded in the project novelty assessment/watch. Teacher-student distillation remains optional and is not an originality claim. The present empirical controller findings are groundwork, not evidence of a gap in these methods.

The contribution-decision block will specify one concrete mechanism, its nearest competitor, assumptions and a small rejection experiment before large-scale data collection. A possible target is empirical control of harmful intervention choices under changing physical execution states and assistance availability, while preserving useful rescue. A formal episode-level guarantee is not promised. The initial scope permits only one autonomous physical correction per episode; this cap does not by itself justify a claim about unrestricted repeated recovery or sequential risk control.

**Required falsifier:** if a direct response-value learner with ordinary held-out calibration/abstention, given the same inputs, outcome data, actions and budgets, matches the proposed completion-versus-harm/assistance trade-off, the stronger mechanism claim is unsupported. A tuned risk/uncertainty router is another required baseline. Sensing must show information-specific benefit beyond matched motion/wait controls; the slow selector must add net value beyond simpler selectors using the same response library.

By 14 December I seek a supervisor decision on whether the precise distinction is worth pursuing and what comparison would reject it. The broad research problem is concrete; methodological novelty remains unresolved. Delay and waiting behavior are experimental factors, not an accepted standalone novelty claim.

## December work programme

**Interim report milestone:** writing begins on 15 December, alongside experiments. By 14 December I will prepare the problem statement, literature comparison, response definitions, proposed method/evaluation outline and verified preliminary evidence. Positive recovery results are not a prerequisite for starting the report. The working chapter plan is in `interim_report_outline.md`; the university template, word/page limit and submission deadline remain to be confirmed. Reserve writing time within the agreed weekly effort.

Available focused effort is 20–30 hours/week. For the remaining December period, the working allocation is approximately 60–85 hours, including contingency. This supports a bounded prototype and first comparison; it does not assume that every hardware or human-assistance claim will be validated by month-end.

| Dates | Work | Deliverable and decision point |
| --- | --- | --- |
| **12–14 Dec** | Finish outcome/response definitions; run the bounded opportunity screen when resources permit; choose one precise contribution and rejection test | Supervisor brief and contribution statement. Resolve scope/originality concerns before large-scale training |
| **15–21 Dec** | Validate one correction first, then test a second mechanism-specific candidate; test evidence acquisition and bounded slow selection; measure cluster throughput | Response-opportunity report showing whether different responses have distinct useful effects |
| **22–28 Dec** | If response/contribution gates pass, freeze splits and protocols, collect staged outcomes, train risk-only/direct-value baselines and the candidate monitor; integrate the five-status interface | Reproducible dataset manifest, first models, and a functioning simulation prototype |
| **29–31 Dec** | Run the supported development comparison, audit intervention harm and costs, and document unsupported response routes | December results memo, initial paper figures/method outline, and a revised January plan based on evidence |

### Explicit targets for 31 December

1. An executable experimental specification covering all five statuses, response budgets, applicability, verification, and outcomes.
2. A failure-mechanism record and two versioned local-correction candidates tested for applicability, rescue and harm; do not claim both are effective if the data disagree.
3. A tested evidence-acquisition procedure and a bounded slow-diagnosis interface, or a clear account of why the proposed procedures did not help.
4. A first response-outcome dataset with pinned configurations, task/episode splits, seeds and finite-sample outcome counts, conditional on meaningful response opportunities.
5. First failure-risk and direct response-value baselines, plus the candidate router and development-only comparisons if the contribution gate is passed. If it fails, report the rejection and revised scope rather than train a knowingly redundant system.
6. An implemented S5 request path and operator protocol. A small measured simulation operator pilot is targeted for the early-January integration block; an emitted request alone is not credited as a successful rescue.
7. A December evidence memo and an updated manuscript outline. The first complete simulation manuscript draft is targeted for 10 January, contingent on the December contribution/evidence gates; the submission-ready paper requires later validation.

## Experimental controls and evaluation

The starting platform remains frozen pi0.5 and LIBERO Spatial, expanding to Goal after the response-opportunity check. Data will include nominal executions, evidence-limited conditions, physically recovery-limited conditions, and naturally occurring failures. Initial-state indices, disturbances, timing, and policy seeds will be recorded separately.

All checkpoints and branches from a source episode remain in one partition; task-generalization claims will use monitor-task-disjoint evaluation. Existing pilot tasks are development data. Final-test tasks and configurations will not be used to tune the router or its thresholds.

Controllers will include always-continue, a tuned fixed escalation ladder, matched risk/uncertainty escalation, a direct response-value learner with ordinary held-out calibration/abstention, and the proposed mechanism. The slow route will be compared with simpler strategy selection using the same permitted actions. If distillation is used, the same student trained directly on the verified outcomes is an essential comparison.

The primary result is task completion versus assistance burden: operator active time/request rate, slow-diagnosis calls/time, and total execution time. I will also report clean-task degradation, intervention rescue/harm, prediction/calibration quality, episode-level false interventions, and status-specific ablations. Lower human usage is not treated as an improvement if completion deteriorates beyond the declared comparison margin.

Re-observation must supply and use new information; a pause alone is a control. Diagnosis and operator waiting will be counted explicitly. The existing 220-step Spatial horizon is retained as an autonomous reference; any longer assistance-inclusive horizon will be predeclared, applied to every comparator, and reported as a modified supervision benchmark. No response receives a fresh deadline or a free simulator pause.

## Resources, risks and scope limits

The RTX 5080 already supports local development and policy inference, but it is shared: the Day 2 process check found active ECM27 simulations and policy workers using approximately 12.5 GB of its 16.3 GB reported memory. New project GPU work is deferred while that workload runs; CPU-only protocol and writing work can proceed. Two university NVIDIA A800 80 GB GPUs are available subject to advance coordination; the environment, queue limits and throughput have not yet been inspected. I will request an allocation for a defined pilot before scheduling larger generation/training jobs.

No large branch allocation is scheduled yet. First complete the 16-episode nominal opportunity screen. The next response pilot is capped at 12 development checkpoints and up to 108 continuations (continue plus up to two available corrections, three declared policy samples), using a predeclared mixture of clean and failing source states. This is procedure development, not a powered efficacy comparison or a calibration dataset. Subsequent sample sizes depend on independent episode counts, observed failure prevalence, response costs and measured throughput; declare them before the confirmatory comparison.

The main risks are insufficient differentiation from existing work, ineffective recovery actions, an unhelpful distinction between evidence acquisition and deliberate diagnosis, and inaccurate assumptions about human availability or timing. Each has an early check. A complex teacher will be removed if it provides no benefit; ineffective response implementations will be revised before training expands. Online experience-library growth, continual policy updating, unrestricted recovery generation, and universal physical-irrecoverability claims are outside the December scope.

## January–March continuation and supervisor decisions

January will focus on completing the simulation evidence and first draft, then validating the clean UR5 policy, response interfaces and measured takeover after robot access begins. February is reserved for held-out simulation/hardware comparisons, essential ablations, manuscript review and reproducibility material. A March journal submission remains conditional on a supported original contribution and complete evidence.

Feedback requested by 14 December:

- Is the five-status decision problem an appropriate primary scope, with the stated limits?
- Which exact method-level distinction and nearest-work comparison should be prioritised before scaling the experiments?
- Are the December deliverables and January hardware scope appropriate for the available effort?
- What advance arrangements are required for the two A800s and the expected UR5 access?

The intended December outcome is a reproducible research prototype with a clear contribution decision and initial evidence—not a claim that recovery, calibration, or human escalation has already been solved.

# December research plan: failure prediction and recovery selection

**Prepared by:** Mayank

**Prepared:** 12 December 2026, for supervisor discussion by 14 December 2026

**Planning period:** 12–31 December 2026

**Status:** Draft for review. Research scope is defined; the precise original mechanism and response protocols require validation.

**Novelty decision, Day 2:** The broad pipeline is not sufficiently differentiated for a methodological novelty claim. A targeted review and recommended narrower question are recorded in `novelty_assessment_2026-12-12.md`. Large-scale generation/training should wait for this decision; the five-status operating scope is retained.

## Purpose and requested feedback

I propose to develop a runtime supervision layer around a frozen vision–language–action policy that predicts task failure and chooses an appropriate response: continue, obtain more evidence, perform a local correction, invoke deliberate autonomous recovery, or request human assistance.

The research question is: **Can the system identify what kind of assistance an execution needs early enough to improve task completion while reducing unnecessary recovery, expensive diagnosis, and human effort?**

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

The first evidence-acquisition candidate is a calibrated wrist-camera viewing motion with fresh images and a fixed reassessment routine. Its benefit will be compared with matched waiting/motion and with withholding the newly acquired information from the reassessor. The first local-recovery candidates target unsuccessful approach/extraction and incorrect placement approach. Their physical parameters and applicability rules will be frozen only after inspecting exact predicates, geometry and measured controller behavior. They are proposals, not established recovery skills.

The slow diagnoser will select from the same permitted correction library as the fast route, with structured outputs and explicit timeout/abstention. The operator route will record availability, response delay, bounded takeover, return to autonomy, and actual outcome. Initial episode caps are one observation acquisition, one slow call, one autonomous physical correction total and one human handoff. Detailed definitions and validation gates are in `failure_and_response_contracts_2026-12-12.md`.

### Numerical formulation

For observation history `h`, remaining budgets `B`, and a specified response protocol `r`, the model estimates:

`q_r(h, B) = P(task completion before the deadline | response r and its declared continuation)`

Outputs cover continuation, evidence acquisition plus reassessment, each local recovery, and deliberate diagnosis plus its selected response. Nominal failure probability is `1 − q_continue`; response benefit is `q_r − q_continue`. Uncertainty, applicability, measured response duration, and resource costs inform selection. A learned human-value estimate will only be used if actual operator data support it; otherwise S5 will use a disclosed, development-tuned escalation rule.

Outcome labels come from executed continuations from saved simulation checkpoints. Success counts and trial counts will both be retained. The frozen base policy will not be updated in the primary study. A compact temporal model is the starting implementation; teacher–student distillation is optional and must outperform direct supervision from the same verified outcomes.

## Current progress and evidence limits

The initial setup uses `pi05_libero` with LIBERO/MuJoCo. GPU inference, both camera views, and the simulation evaluation loop are working.

| Check | Current evidence | Interpretation |
| --- | --- | --- |
| Clean execution smoke test | 10/10 Spatial tasks, one trial per task | Confirms integration; not a robust benchmark estimate |
| Corrected checkpoint restoration | 17/17 selected continuations matched | Tested across three source episodes |
| Fresh-process restoration | 17/17 matched, with zero reported position/velocity error | Same installation; cross-machine fidelity remains to be checked |
| First intervention pilot | Continue 8/15; hold 7/15; upward retract 6/15 | Five correlated checkpoints, three policy seeds each; not an efficacy result |

The pilot artifacts have been checked locally: 45 finite action/state traces with consistent video frame counts and passing stored controls. Selected visual comparisons show unsuccessful bowl extraction and unsuccessful placement, as well as interventions that spoil otherwise successful continuations. The upward action did not rescue an additional trial beyond holding. These findings motivate phase-aware recovery design rather than scaling that motion as a general recovery.

No learned failure predictor, validated five-status controller, or physical-arm result is claimed at this stage.

## Contribution and closest prior work

The candidate contribution is **a learned escalation mechanism that estimates the marginal value of obtaining evidence, applying a correction, invoking deliberate recovery, or asking a human, using outcome-verified supervision under explicit time and assistance costs**. This is a proposed direction, not a completed novelty claim.

The closest comparison must include [SAFE](https://vla-safe.github.io/) for lightweight failure monitoring; [SafeLoop](https://arxiv.org/html/2609.26313v1) for frozen-policy hazard prediction and rollback; [RESCUE](https://arxiv.org/html/2610.13516v1) for counterfactual intervention evaluation; and [ActiveMoMa](https://arxiv.org/html/2612.03729v1) for verified recovery distillation. Budget-aware human gating also has precedent in [ThriftyDAgger](https://proceedings.mlr.press/v164/hoque22a.html). Teacher–student architecture alone would not differentiate the work from existing distillation approaches such as [Fast-ThinkAct](https://arxiv.org/html/2601.09708v1).

The first implementation will share a compact temporal representation across nominal-failure and response-completion predictions. A router will use those estimates, uncertainty, applicability and remaining budgets to decide whether acquiring evidence or invoking the slow selector is worthwhile. Branch labels will use fixed downstream routines; the full escalating controller will be evaluated separately. This is a concrete implementation baseline, not yet an original algorithm.

The decisive falsifier is that a tuned risk/uncertainty router or direct response-value learner, given the same information, actions and budgets, matches the proposed completion-versus-assistance trade-off on held-out episodes/tasks. A lack of information-specific benefit from re-observation, or of net benefit from slow diagnosis, would also invalidate the corresponding mechanism claim. By 14 December I will refine the exact missing capability relative to the closest methods with supervisor feedback. The current honest assessment is that the research question is worth testing, while method-level novelty remains unresolved.

The Day 2 review added particularly close work: [Reasoning on Call](https://arxiv.org/html/2611.26341v1) already combines event-triggered agent review with several execution repairs; [RoboIntervene](https://arxiv.org/html/2612.05133v1) learns intervention judgment and executable corrections; [CheckVLA](https://arxiv.org/html/2607.26789v2) explicitly handles latency-feasible repair. A [confidence-aware human recovery framework](https://emprise.cs.cornell.edu/modularhil/paper.pdf) also selects which module to query and whether to ask a human under workload costs. Neither adding more response categories nor adding latency costs resolves these overlaps.

**Recommended focus for supervisor discussion:** Can the supervisor learn which assistance will still work after its response delay, and select a feasible robot behavior while waiting? The proposed target is completion conditioned on response, delay and waiting behavior, rather than failure risk alone. This remains a candidate empirical/systems contribution, not a proven new algorithm or an accepted project pivot. Its first gate is to establish useful state-dependent differences under controlled delays and wait behaviors, then compare against equally delay-aware rules and direct learners. If those simpler methods explain the gains, the stronger mechanism claim is rejected. The detailed review identifies remaining full-text checks before this gap can be claimed.

## December work programme

Available focused effort is 20–30 hours/week. For the remaining December period, the working allocation is approximately 60–85 hours, including contingency. This supports a bounded prototype and first comparison; it does not assume that every hardware or human-assistance claim will be validated by month-end.

| Dates | Work | Deliverable and decision point |
| --- | --- | --- |
| **12–14 Dec** | Freeze outcome/precursor definitions; specify five response contracts; complete the closest-work comparison and falsifying test | Supervisor brief and contribution statement. Resolve scope/originality concerns before large-scale training |
| **15–21 Dec** | Inspect failure mechanisms on independent initial states; implement two bounded local corrections, one evidence-acquisition protocol, and structured slow diagnosis; benchmark GPU access | Response-opportunity report showing whether different responses have distinct useful effects |
| **22–28 Dec** | Freeze task/episode splits; extend logging; collect the first verified outcome dataset; train risk-only and response-value baselines; build the five-status router and operator-request interface | Reproducible dataset manifest, first models, and a functioning simulation prototype |
| **29–31 Dec** | Run an integrated development comparison, check clean-task harm and response costs, and analyse failures | December results memo, initial paper figures/method outline, and a revised January plan based on evidence |

### Explicit targets for 31 December

1. An executable experimental specification covering all five statuses, response budgets, applicability, verification, and outcomes.
2. A failure-mechanism record and two tested local-recovery candidates, with both rescue and harm results.
3. A tested evidence-acquisition procedure and a bounded slow-diagnosis interface, or a clear account of why the proposed procedures did not help.
4. A first response-outcome dataset with pinned configurations, task/episode splits, seeds, and finite-sample outcome counts.
5. First failure-risk and response-value predictors, an integrated router, and development-only comparisons.
6. An implemented S5 request path and operator protocol. A small measured simulation operator pilot is targeted for the early-January integration block; an emitted request alone is not credited as a successful rescue.
7. A December evidence memo and an updated manuscript outline. The first complete paper draft is targeted for 10 January.

## Experimental controls and evaluation

The starting platform remains frozen pi0.5 and LIBERO Spatial, expanding to Goal after the response-opportunity check. Data will include nominal executions, evidence-limited conditions, physically recovery-limited conditions, and naturally occurring failures. Initial-state indices, disturbances, timing, and policy seeds will be recorded separately.

All checkpoints and branches from a source episode remain in one partition; task-generalization claims will use monitor-task-disjoint evaluation. Existing pilot tasks are development data. Final-test tasks and configurations will not be used to tune the router or its thresholds.

Controllers will include always-continue, a tuned fixed escalation ladder, matched risk/uncertainty escalation, a direct response-value learner, and the proposed mechanism. The slow route will be compared with simpler strategy selection using the same permitted actions. If distillation is used, the same student trained directly on the verified outcomes is an essential comparison.

The primary result is task completion versus assistance burden: operator active time/request rate, slow-diagnosis calls/time, and total execution time. I will also report clean-task degradation, intervention rescue/harm, prediction/calibration quality, episode-level false interventions, and status-specific ablations. Lower human usage is not treated as an improvement if completion deteriorates beyond the declared comparison margin.

Re-observation must supply and use new information; a pause alone is a control. Diagnosis and operator waiting will be counted explicitly. The existing 220-step Spatial horizon is retained as an autonomous reference; any longer assistance-inclusive horizon will be predeclared, applied to every comparator, and reported as a modified supervision benchmark. No response receives a fresh deadline or a free simulator pause.

## Resources, risks and scope limits

The RTX 5080 already supports local development and policy inference, but it is shared: the Day 2 process check found active ECM27 simulations and policy workers using approximately 12.5 GB of its 16.3 GB reported memory. New project GPU work is deferred while that workload runs; CPU-only protocol and writing work can proceed. Two university NVIDIA A800 80 GB GPUs are available subject to advance coordination; the environment, queue limits and throughput have not yet been inspected. I will request an allocation for a defined pilot before scheduling larger generation/training jobs.

The first automated labeling allocation is up to 20,160 branches, conditional on response validity and measured throughput. This is a planning ceiling rather than a statistical sample-size guarantee. Data collection will be staged rather than launched in full before the response protocols work.

The main risks are insufficient differentiation from existing work, ineffective recovery actions, an unhelpful distinction between evidence acquisition and deliberate diagnosis, and inaccurate assumptions about human availability or timing. Each has an early check. A complex teacher will be removed if it provides no benefit; ineffective response implementations will be revised before training expands. Online experience-library growth, continual policy updating, unrestricted recovery generation, and universal physical-irrecoverability claims are outside the December scope.

## January–March continuation and supervisor decisions

January will focus on completing the simulation evidence and first draft, then validating the clean UR5 policy, response interfaces and measured takeover after robot access begins. February is reserved for held-out simulation/hardware comparisons, essential ablations, manuscript review and reproducibility material. A March journal submission remains conditional on a supported original contribution and complete evidence.

Feedback requested by 14 December:

- Is the five-status decision problem an appropriate primary scope, with the stated limits?
- Which exact method-level distinction and nearest-work comparison should be prioritised before scaling the experiments?
- Are the December deliverables and January hardware scope appropriate for the available effort?
- What advance arrangements are required for the two A800s and the expected UR5 access?

The intended December outcome is a reproducible research prototype with a clear contribution decision and initial evidence—not a claim that recovery, calibration, or human escalation has already been solved.

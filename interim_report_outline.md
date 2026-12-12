# Interim report writing outline

Working title: **Failure Prediction and Intervention Selection for Frozen Vision-Language-Action Policies**.

Writing starts **15 December 2026**, alongside experiments. This milestone does not depend on obtaining positive recovery results first. The university template, submission deadline and page/word limit remain to be confirmed; the structure below can be adapted without delaying the initial writing.

## Material to prepare by 14 December

- [ ] Problem statement, research questions and bounded project objectives.
- [ ] Closest-work comparison with the candidate distinction and strongest falsifier; explicitly mark unresolved novelty.
- [ ] Definitions of failure, intermediate error, response-relative recoverability and the five operating responses.
- [ ] Method diagram and response contracts, distinguishing implemented components from proposals.
- [ ] Initial decision-cost formulation and cost measurements to collect; distinguish it from the predictor's training loss. Final weights and thresholds require development data.
- [ ] Experimental platform, provenance, data partitions, baselines, metrics and validity controls.
- [x] Existing verified setup, predicate, nominal-execution and controller evidence with source artifacts.
- [x] December work plan, risks and January-March continuation in the supervisor brief.

The checklist is a preparation target, not a claim that the unresolved method or responses are already validated. Use supervisor feedback from the 14 December discussion to revise the contribution hypothesis.

## 1. Introduction and objectives

Explain the task: a frozen VLA can fail, but an intervention can also disrupt successful execution. Motivate predicting continuation outcome and the usefulness/downside of permitted assistance. State the publication goal as a research objective rather than an achieved contribution.

Present the main question and subquestions: when continued execution is likely to fail; whether a bounded response can improve completion; whether extra observations or deliberate selection justify their costs; and when the controller should request a human. All five operating categories remain in scope, with unsupported routes labelled honestly.

Ready source material: `supervisor_december_brief_2026-12-14.md` and `failure_and_response_contracts_2026-12-12.md`.

## 2. Background and related work

Introduce frozen VLA execution, failure monitoring, recovery/intervention selection, active observation, selective reasoning and human assistance. Compare closest work by inputs, actions, learning targets, intervention costs, verification and evaluation assumptions, rather than listing papers independently.

Use the dated novelty assessment/watch and primary sources to distinguish established ingredients from the proposed hypothesis. Counterfactual branches, multiple responses, compact monitors, distillation and calibrated harm gating are not themselves originality claims. State which mechanism still requires a contribution decision.

Ready source material: `novelty_assessment_2026-12-12.md`, `novelty_watch.md` and the supervisor brief's closest-work table. Recheck primary sources when converting notes into report claims and references.

## 3. Problem formulation and operating responses

Define observation history, instruction, frozen policy, remaining physical/elapsed budgets and response availability/applicability. Explain task success/failure separately from intermediate mistakes and physical irrecoverability. Report the benchmark predicate unchanged, with release/stability as separate diagnostics.

Describe S1 continue, S2 acquire evidence, S3 bounded correction, S4 deliberate selection and S5 human assistance. These are justified response choices, not five thresholds on one danger score. Protective limits and reset/abandon outcomes are separate.

Introduce response-conditioned completion estimates `q_r(h,B)`, nominal failure risk `1-q_C`, and response benefit relative to continuation. Keep predictive uncertainty, action feasibility, remaining budgets and resource preferences distinct. Human value requires measured data or an explicitly disclosed rule.

## 4. Proposed methodology

Describe the compact temporal monitor and response-selection mechanism at the level actually decided by 14 December. Label unimplemented parts as proposed. Include the strongest direct response-value baseline with ordinary held-out calibration/abstention; the candidate mechanism must be distinguished from that baseline.

Specify fixed downstream routines for outcome labels and separate full-controller evaluation. Explain runtime verification versus offline simulator auditing. State action, gripper, motion, latency and abstention contracts for every response, including candidates that remain unsupported.

Separate the training objective from the decision objective. A provisional expected-cost formulation can combine predicted task failure with measured time, operator effort and compute preferences. Harm must also be audited explicitly; do not assume it can be inferred from failure risk alone. Charge waiting/diagnosis time consistently and avoid an unexplained duplicate deadline penalty. Choose weights/thresholds on development data and report trade-off curves rather than inventing favorable constants.

## 5. Experimental setup and evaluation plan

Document pi05_libero, LIBERO/MuJoCo, the two Python environments, source/model versions, hardware, seeds, code commits and artifact hashes. Explain full-state restoration and repeated controls, including their tested scope and cross-machine limitations.

Describe nominal and stress conditions separately. Keep all states/branches from one source episode in the same eventual partition; reserve monitor-task-disjoint evaluation for task-transfer claims. Pilot states remain development data. Declare future sample sizes and margins before confirmatory comparisons.

Baselines: continuation, fixed rules, risk/uncertainty routing and a calibrated direct response-value learner. Compare slow selection and sensing against matched information/action/cost controls. Metrics cover completion, intervention rescue/harm, assistance burden, time, prediction quality and calibration where data support it. An emitted human request is not counted as a rescue.

## 6. Preliminary results and discussion

Existing evidence can already support this chapter, with appropriately limited claims:

| Evidence | Reportable result | Boundary |
| --- | --- | --- |
| Setup/clean-task execution | pi05 inference and both cameras work; earlier 10/10 one-trial Spatial smoke test | Integration check, not a robust success estimate |
| Restore audits | Earlier selected restore and fresh-process controls pass | Same-host/software scope; no cross-machine guarantee |
| Goal inspection | Installed predicate explains selected success/failure labels | Official success does not certify released/stable placement |
| Fresh nominal development episodes | Four successes and eight passing checkpoint controls | Clean controls; no demonstrated recovery benefit |
| Short motion calibration | Reproducible state-dependent motion under zero and Z inputs | Zero delta is not stationary |
| Fixed-anchor comparison | Matched translation improves at 7/8 checkpoints, orientation at 5/8; one fixed-anchor displacement stop | Selected correlated states, at most 0.25 s, no universally validated wait |

Use paired tables and matched-duration plots. Explain negative findings, source-code assumptions and faults honestly. Add failure-screen and response-opportunity results only after execution and artifact verification. Do not insert placeholder predictor accuracy, recovery rates or novelty claims.

Ready sources: `goal_inspection_review_2026-12-12.md`, `motion_calibration_review_2026-12-12.md`, `hold_comparison_review_2026-12-12.md`, reviewed `results/` manifests and the daily progress records.

## 7. Progress, limitations and remaining work

Assess objectives against implemented evidence and describe compute access, response usefulness, data sufficiency, human interfaces and methodological novelty as separate risks. Include the bounded natural-failure screen, correction-opportunity tests, monitor/data milestones and the mid-January UR5 dependency. Preserve the March submission objective while making its evidence/contribution gates explicit.

## Writing schedule

| Period | Writing deliverable |
| --- | --- |
| 12-14 December | Complete the preparation pack and obtain supervisor feedback; do not wait for a finished system |
| From 15 December | Begin introduction, related work, definitions and experimental setup from existing evidence |
| Following writing blocks | Draft the proposed method, cost accounting and evaluation plan; clearly mark hypotheses and unimplemented components |
| As experiments complete | Add verified results, figures, limitations and decisions to a living report |

Reserve approximately 5-7 hours per week for writing within the agreed 20-30 total focused hours, rather than adding that workload on top. The final submission date and university format will determine the completion schedule once confirmed. Writing should continue even if an experiment is negative or compute is unavailable.

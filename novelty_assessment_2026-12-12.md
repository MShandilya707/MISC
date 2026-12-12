# Novelty decision: failure prediction and recovery supervision

12 December 2026, Asia/Singapore. Targeted primary-source review. This recommends a research focus; it does not claim an accepted change of scope or prove that no equivalent work exists.

## Decision

**The current broad proposal is not sufficiently differentiated to claim methodological novelty. Do not scale data collection on the assumption that it is.** A frozen VLA, compact monitor, several corrections, selective slow reasoning, human handoff and verified teacher/student training are established ingredients. The five statuses are a useful operating vocabulary, not the contribution.

The infrastructure work remains useful. It gives us audited branching and a functioning frozen-policy baseline for testing a narrower question. It does not settle originality.

## What the closest work already covers

| Primary source | Mechanism inspected | Consequence for our claim |
| --- | --- | --- |
| [RESCUE, 9 October 2026](https://arxiv.org/html/2610.13516v1), Method III and Discussion V | Restored-state intervention success/cost values and response-dependent recoverability horizons; experiments compare continuation and a fixed recovery | Our branch labels, response-relative recoverability and common-budget evaluation are not new. Adding more actions alone is a weak distinction |
| [SafeLoop, September 2026](https://arxiv.org/html/2609.26313v1), method/implementation and abstract | Frozen-policy hazard prediction, time-to-hazard, safe anchors and rollback decisions | Frozen wrapping, proactive intervention and hazard timing are already covered |
| [ActiveMoMa, 2 December 2026](https://arxiv.org/html/2612.03729v1), verified distillation method | Executed retry candidates supervise retry/replan, parameters and replan targets | Executed outcomes instead of teacher judgments, including failed candidates, are not sufficient novelty |
| [Reasoning on Call, 19 November 2026](https://arxiv.org/html/2611.26341v1), Section 3.3 | Progress/contact/transition events trigger agent review; execution repair includes prefix shortening, local refinement and takeover | A fast monitor calling a slow agent for different corrective responses is already studied |
| [RoboIntervene, 3 December 2026](https://arxiv.org/html/2612.05133v1), Sections 3-4 | Intervention annotations and verified tool-call corrections train intervention judgment and correction generation | An intervention/correction dataset or learned when-and-how supervisor needs a sharper distinction |
| [CheckVLA, version 2 dated 7 December 2026](https://arxiv.org/html/2607.26789v2), Method and Appendix J | Action-conditioned verification, latency-feasible suffix repair and fixed-trigger delay sweeps | Accounting for latency, repair feasibility and shrinking intervention windows is not by itself new |
| [Confidence-Aware Human-in-the-Loop Recovery, HRI 2026](https://emprise.cs.cornell.edu/modularhil/paper.pdf), Sections 3-4 | Module selection plus human-query decisions using calibrated confidence and workload costs | Separating perception/planning/control assistance and pricing human burden already have direct precedent |
| [ThriftyDAgger](https://proceedings.mlr.press/v164/hoque22a.html), official abstract inspected | Budget-aware novelty/risk gating of human intervention | Human escalation and reducing requests are not new claims |
| [Sentinel-VLA](https://proceedings.mlr.press/v306/li26fm.html), official abstract inspected; full PDF inaccessible in this review | Status monitoring triggers on-demand reasoning/error recovery and is paired with continual learning | 'Metacognitive' status-triggered reasoning is not a differentiator |
| [RESETTLE](https://arxiv.org/html/2610.12185v1), method overview and latency analysis | Disagreement-triggered reference-based corrective control for frozen policies | Low overhead local recovery is also a crowded contribution |
| [Resource-Bounded Sensing and Planning, 1996](https://cdn.aaai.org/Symposia/Spring/1996/SS-96-04/SS96-04-021.pdf), full short position paper | Trades information quality against computation time and changing physical context | 'Value of observation/computation' is a classical formulation, not something we can claim to invent |

Additional primary indexed abstracts surfaced: [Make pi0.5 Learn to Call Astra](https://arxiv.org/abs/2610.14117), [VLA Handover](https://arxiv.org/abs/2611.08987), and [When Does Test-Time Physical Diagnosis Pay?](https://arxiv.org/abs/2609.22299). They respectively flag selective learned assistance calls, failure-based local/server switching, and whether acquired evidence is actually used. Direct full-text retrieval failed here; do not infer detailed exclusions or current-version assumptions from these abstracts. They remain mandatory checks before claiming the gap below. Some search hits had unverified publication timing; they are not treated as established pre-12-December prior art.

This is a targeted novelty screen, not an exhaustive survey. No source code was reproduced or benchmark result independently verified in this review. Source publication results are not our experimental results.

## Recommended narrower question

**Can a frozen-policy supervisor learn which assistance will remain effective after its response delay, and select both that assistance and a feasible behavior while waiting?**

This is a proposed empirical/systems contribution with a learned controller, not yet an original algorithm. It asks for more than subtracting a time cost: the same delay may change the physical state, destroy one response's applicability, or make another response preferable. The waiting behavior can change that outcome too.

For example, a clearer view may justify a local correction in a stable scene; in a fragile grasp, the same viewing motion or time spent consulting an agent may lose the opportunity to recover. This is a motivating hypothesis, not something demonstrated by yesterday's videos. Do not use an emergency slipping object as a theatrical example unless the chosen observation/control rate can actually resolve it.

Keep the five statuses as the interface. Focus the claimed contribution on selecting the response and its execution timing/behavior, rather than trying to publish five unrelated predictors or five novel recovery skills. S5 requires measured operator data for human-performance claims. An artificial delay is not a simulated successful human intervention.

## Concrete technical hypothesis

Replace one completion number per response at a nominal latency with an outcome model:

`q(h, r, delta, w, B) = P(task completion | response r becomes usable after delta, waiting behavior w, remaining budgets B)`.

Here r is a fixed versioned response protocol, delta is its delay, and w is one of a small validated set such as continuing the committed policy or a task-appropriate hold. Any stabilizing motion is itself an action with applicability, risk and budget cost, not a free safety assumption. Start with two feasible waiting behaviors; do not add a new learned stabilization policy just to support this hypothesis.

At runtime, compare feasible response/wait pairs using measured or estimated latency and declared assistance preferences. If delay is uncertain, evaluate over its estimated distribution and report sensitivity. Recheck stale advice and applicability at execution time; count abstentions and timeouts. These implementation choices are conventional tools. Their novelty would have to come from a demonstrably missing capability and its verified effects, not the equation or an extra neural-network input.

Intervene on delay and waiting behavior from the same audited checkpoint while keeping the response, policy-noise protocol and overall deadline controlled. Query contexts must reflect what the actual response saw at its request time; do not give a delayed model knowledge of future images unless the deployed protocol streams them too. Record successful and unsuccessful outcomes. Do not impose monotonic decay or assume one irreversible boundary: delay can sometimes help, and recoverability can return.

The important finding would be repeatable state-dependent changes in the best response/wait pair that simpler risk and fixed-cost controllers miss. Whether learning the full surface is necessary must be tested against simpler delay-aware rules and regressors.

## Experiment that could justify or reject the direction

1. **Opportunity test before a new model:** use development states with legitimate failures/ambiguity. Cross several calibrated delay levels with two feasible wait behaviors and the effective bounded responses. Keep initial states independent of the existing pilot and reserve final-test tasks. Verify that response rankings or useful outcomes actually change; a uniform loss from less remaining time is weak evidence for a new mechanism.
2. **Strong comparisons:** risk/uncertainty escalation; a direct response-value learner without delay conditioning; the same learner with latency inputs and a single wait; a tuned delay-aware rule with both waits; a joint response/delay/wait learner. Share data, observation access, response library, budgets and model-capacity accounting. Adapt the nearest executable published mechanism under disclosed limits; do not rely exclusively on invented weak baselines.
3. **Primary evidence:** held-out completion versus human/slow-call burden, clean-task harm and robustness to changed latency. Include paired branch rescue/harm and model calibration, with source-episode grouping. A higher failure-prediction AUROC alone does not support the controller claim.
4. **Ablations:** remove delay conditioning; fix waiting behavior; replace state-conditioned latency effects with one global penalty; charge realistic delays to every comparator; withhold acquired evidence only in the information-use control.
5. **Rejection rule:** if simple matched delay-aware controllers explain the gains, or no useful response/wait interactions exist in independently chosen states, reject the stronger learned-mechanism claim. A careful negative analysis may be useful, but it is not an automatic March journal paper.

Avoid a full Cartesian dataset initially. Measure a small staged pilot and throughput; the earlier 20,160-branch ceiling does not automatically cover the added factors. Do not inflate that ceiling without an allocation and a justified collection design.

## Novelty gate and change to the December plan

**Current verdict: revise, not claim novelty.** Before large generation/training, resolve the primary full-text leads, make a one-sentence difference from RESCUE plus CheckVLA/RoC, and run the opportunity test when a GPU slot is available. Keep the failure/response contracts and audited simulator as reusable groundwork.

By 14 December the professor should receive the overlap assessment, this recommended candidate, its assumptions and falsifier. Do not write 'we propose a novel framework' as if the gap were established. Ask the supervisor whether an empirical/systems contribution of this scope is appropriate for the intended journal and whether a stronger algorithmic distinction is required.

Do not silently replace the accepted project with this candidate: Mayank still decides the focus. The immediate recommendation is to prioritize that decision over more general baseline rollouts, bigger teachers, or a taxonomy-only dataset.

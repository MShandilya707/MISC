# Novelty watch and contribution evidence

Updated 12 December 2026, Asia/Singapore. Maintain during project research sessions and summarize material changes in the daily progress record. This is a standing research instruction, not an independently running search or notification schedule.

## Working direction

Investigate reliable intervention selection for a frozen VLA: predict response benefit and downside, decide when evidence supports intervention, verify outcomes, and measure intervention-caused task failure over the supervised episode. Retain failure prediction and all five operating responses. pi0.5, LIBERO and the audited checkpoint machinery remain the development platform.

This direction is a candidate, not a proven novel method. Response-value prediction was already in the plan. The proposed change of emphasis is to outcome-based intervention reliability and abstention, rather than treating the five-stage architecture or an additional prediction head as the contribution. Calibration methods themselves must be attributed to existing work.

## What to look for

- A precise capability or assumption distinguishing the candidate from its nearest method; verify it in the actual methods, not just the abstract.
- Repeatable physical situations where that distinction changes the best decision and cannot be explained by a simpler matched controller.
- Useful existing components, data or code that shorten implementation without becoming a false originality claim.
- Strong experiments, fair controls and counterexamples that can sustain or disprove the proposed claim.
- New competing work, overlooked older work, and results that narrow or eliminate the gap. Report these promptly rather than selecting only supportive evidence.

For every material lead record: publication/version date; primary source and section; existing capability; proposed difference; evidence still needed; strongest comparison; estimated implementation/data cost; and decision (retain, investigate, revise or reject).

## Current claim register

| Candidate claim | Existing overlap and source | What could support a distinction | Current status |
| --- | --- | --- | --- |
| Control failures caused by an adaptive sequence of physical recovery decisions | [CheckVLA, Method, Eq. 7](https://arxiv.org/html/2607.26789v2) limits its formal guarantee to an unnecessary first intervention; [GUARD, Section 4.2 and Appendix F](https://arxiv.org/html/2611.23886v1) controls harmful correction of frozen classification outputs | A precisely defined episode-level loss, justified calibration procedure for the full controller, and useful rescue under the same harm/assistance constraints as strong baselines | Main candidate to investigate. No formal or novelty guarantee established |
| Choose whether to acquire evidence before paying its cost | [ForkCast, Sections III-A/B/D](https://arxiv.org/html/2610.18650v1) acquires candidate views before selection; preliminary probing is outside its prediction horizon and camera updates do not count as arm-control steps | Show a useful pre-acquisition decision with honestly charged sensing/motion costs; compare against cost-aware active-perception methods, not only ForkCast's original convention | Secondary mechanism candidate. Active sensing/value of information are established |
| Select assistance with delay and waiting behavior accounted for | [RESCUE](https://arxiv.org/html/2610.13516v1) studies response-relative horizons/cost; CheckVLA handles latency-feasible repair; [resource-bounded sensing/planning](https://cdn.aaai.org/Symposia/Spring/1996/SS-96-04/SS96-04-021.pdf) is classical | Useful state-dependent response/wait interactions beyond equally delay-aware rules and direct learners | Experimental factor/candidate; not a standalone novelty claim |
| Learn intervention usefulness from executed alternatives | [RESCUE](https://arxiv.org/html/2610.13516v1), [ActiveMoMa](https://arxiv.org/html/2612.03729v1), [RoboIntervene](https://arxiv.org/html/2612.05133v1), and [CIR](https://arxiv.org/html/2610.00372v1) provide direct precedents | A distinct learning or control capability, with matched data and execution access | Established ingredient; insufficient alone |
| Add calibrated abstention or a harm threshold | [GUARD](https://arxiv.org/html/2611.23886v1) and [Risk-Controlled Post-Processing of Decision Policies](https://arxiv.org/html/2605.06479v1) already study related statistical decisions | A substantive sequential physical-control problem and demonstrated benefit; an application of a known threshold alone is insufficient | Established tools; do not present as invented here |
| Five statuses, selective reasoning, human handoff or distillation | Prior work summarized in the dated novelty assessment; includes RoC, Sentinel-VLA, ThriftyDAgger and ActiveMoMa | They can organize the implementation and evaluation, but do not establish originality | Components/interface, not contribution claims |

## Evidence discipline

Keep four labels separate: verified fact about prior work; candidate gap; demonstrated result of our own experiment; and supported contribution claim. The register currently contains no demonstrated new algorithm or validated full-system result.

The initial intervention pilot is only motivation: hold rescued one paired trial and harmed two; retract rescued one and harmed three. The 15 pairs are correlated development observations, not a calibrated harm bound. A failed intervention is not automatically intervention-caused harm; compare against continuation under the declared evaluation protocol.

If paired outcomes use shared policy seeds, disclose that coupling. Do not imply both potential outcomes of an actual physical deployment were observed. Define marginal harm, harm among interventions, net completion change and resource costs separately. Controlling one does not automatically control the others.

A calibration claim needs its actual assumptions and data budget. Correlated checkpoints are not independent calibration episodes. Changing a threshold can change later states/actions and need not produce a monotone closed-loop loss. A static monotone correction guarantee cannot be copied onto an adaptive robot router without justification. Do not assume a perfectly safe recovery or human fallback. Any matched-distribution statistical result must be distinguished from empirical task/condition transfer and hardware results.

## Bounded next decision

Use the agreed 6-8 focused-hour contribution-decision block to choose one central claim, inspect the strongest alternatives, and specify the smallest rejection test. Keep the cost of testing below full-scale collection/training. Actual physics experiments require an available GPU slot; unavailable compute is a pending test, not evidence in favor of a hypothesis.

For the 14 December professor brief, separate the working direction, known overlap, proposed difference, implementation costs and falsifier. Include significant contrary evidence. Do not silently change the accepted project whenever a new paper appears; revise only when it changes the contribution or feasibility decision.

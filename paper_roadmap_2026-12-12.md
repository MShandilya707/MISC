# Five-status failure prediction and recovery: revised paper roadmap

Version 2 — 12 December 2026, Asia/Singapore. Supersedes the earlier narrow intervention-only roadmap.

**Agreed scope:** a frozen-VLA supervision system that predicts when execution is going wrong and chooses among continuing, gathering evidence, local correction, deliberate autonomous recovery, and human assistance.

**Resources:** Mayank can give 20–30 focused hours/week through mid-January. Development machine: RTX 5080 on aav-sim. University access: two NVIDIA A800 80 GB GPUs, requiring advance notification/coordination; environment and allocation limits have not yet been inspected. UR5 access is expected in mid-January; exact access and clean-task execution remain to be verified.

**Supervisor deadline:** Mayank intends to send a complete December research brief by 14 December. The first content draft is `supervisor_december_brief_2026-12-14.md`; revise it with the contribution/falsifier and response-contract decisions before sending.

**Targets:** working simulation system and complete first draft by 10 January 2027; final evidence and manuscript during February; aim for journal submission on 1 March, with a proposed buffer through 15 March. These are research targets, not promises of a positive result or acceptance.

## 1. What the paper should answer

**Can a robot learn which kind of assistance it needs, early enough to obtain that assistance, and complete more tasks with less unnecessary recovery, slow reasoning, and human effort?**

Failure prediction remains central. The response depends on what is missing: evidence, a known corrective motion, a more deliberate recovery decision, or capability beyond the autonomous system.

The contribution cannot simply be five named states or a larger collection of components. The candidate is a learned, outcome-verified escalation mechanism that distinguishes these needs and chooses a worthwhile response under a shared deadline. Its exact originality is still subject to the closest-work comparison and the first decision checkpoint below.

### Accepted operating vocabulary

| Status | Interpretation | Response | Evidence needed to justify it |
| --- | --- | --- | --- |
| S1 — On track | Continuing is justified | Continue frozen pi0.5 | Competitive completion without unnecessary assistance |
| S2 — Uncertain / needs evidence | Observations are insufficient for a reliable decision; obtaining evidence is feasible | Bounded re-observation, then reassess | New information improves the subsequent decision beyond a matched pause or motion |
| S3 — Locally recoverable | A known bounded correction is supported | Execute local recovery, verify, resume | Repeatable improvement over continue/hold with the same remaining budget |
| S4 — Needs deliberate autonomous recovery | Fast correction is not adequately supported, but autonomous diagnosis/strategy selection may help | Slow diagnosis over permitted strategies, execute and verify | Better decisions than the fast route and simple rules after charging diagnosis time |
| S5 — Needs human assistance | Available autonomous responses are not sufficiently justified within the operating constraints | Defined handoff and human request | Measured operator response, burden, and outcomes; no perfect-rescue assumption |

S2 and S4 are different hypotheses: more evidence may help S2; better interpretation or strategy selection using the available evidence may help S4. Both can coexist, so statuses are decision summaries, not mutually exclusive physical truths. The system can jump between them. S1 does not certify safety; S5 does not prove physical irrecoverability. Protective stopping is independent. Abandonment and reset are separate task outcomes.

The five distinctions are accepted by Mayank. Exact thresholds, action implementations, and quantitative boundaries still need evidence.

## 2. Current position and usable assets

| Completed | Evidence | What it does not establish |
| --- | --- | --- |
| Linux storage and isolated environments | Root reports 815 GB total/509 GB available; separate policy/simulator environments | University allocation readiness |
| Frozen pi05 and rendering | GPU inference and both EGL camera views passed | Robustness or physical transfer |
| Clean smoke evaluation | Spatial 10/10, one episode/task | Benchmark success rate |
| Corrected state/runtime replay | 17/17 selected continuations matched | Universal snapshot completeness |
| Fresh-process replay | 17/17 matched, zero reported position/velocity error | Cross-machine fidelity |
| Controlled new-query pilot | Prefix-observation and repeated seeded-continuation checks completed | Learned monitoring performance |
| First intervention comparison | Continue 8/15, hold 7/15, upward retract 6/15 | A useful recovery library |

The original setup/replay results come from the user's terminal logs. The recovery-pilot report, 45 traces and 45 video frame counts have now been checked locally, with selected visual review documented in `pilot_video_review_2026-12-12.md`. The pilot contains five correlated checkpoints with three policy seeds each. It showed both rescue and harm; upward retraction rescued no additional trial beyond holding.

The existing harness supplies restored states, controlled continuations, timing, traces, and videos. We can extend it rather than replace the environment. The Linux root remains `/home/robotx/misc`.

## 3. The scientific claim and novelty checkpoint

### Candidate contribution

**Day 2 novelty gate:** see `novelty_assessment_2026-12-12.md`. The broad combination below is not sufficiently differentiated for a methodological novelty claim. The review added RoC, RoboIntervene, CheckVLA's latency analysis, confidence-aware module/human querying, and classical resource-bounded sensing/planning. The recommended question is response selection conditioned on delay and feasible waiting behavior, but this is a candidate requiring Mayank's/supervisor's focus decision and an early opportunity test, not established originality. Do not scale the labeling allocation while assuming the generic five-status pipeline is novel. The audited infrastructure and response contracts remain useful.

**Predict the marginal value of obtaining evidence, invoking deliberate recovery, executing a local correction, or asking a human, and learn a fast escalation decision from verified outcomes.**

This is the direction to investigate, not an established novelty claim. Merely writing expected utilities, training a multi-head predictor, or distilling a teacher would not automatically make a new method.

The intended paper would need to establish:

1. Distinct response needs exist: similar nominal failure risk can justify different assistance.
2. The proposed mechanism predicts those differences better than simple risk/uncertainty rules or a direct response-value learner.
3. The resulting full controller improves completion/resource trade-offs on held-out conditions and, where measured, real hardware.

### Closest-work obligations

| Work | Existing overlap | What must be differentiated |
| --- | --- | --- |
| [SAFE](https://vla-safe.github.io/) / [VLA-FAIL](https://arxiv.org/abs/2606.21386) | Lightweight VLA failure signals | Failure prediction alone is a component/baseline |
| [SafeLoop](https://arxiv.org/html/2609.26313v1) | Frozen-policy hazard forecasts, rollback, privileged training | A frozen wrapper, training-time privilege, or a learned decider is not enough |
| [RESCUE](https://arxiv.org/html/2610.13516v1) | Counterfactual intervention value and budget-sensitive evaluation | Branching-based recovery labels and value-aware evaluation are established |
| [ActiveMoMa](https://arxiv.org/html/2612.03729v1) | Verified recovery distillation and retry/replan selection | Teacher/student recovery decisions need a concrete distinction |
| [Fast-ThinkAct](https://arxiv.org/html/2601.09708v1) | Latent teacher/student planning | Distillation is an available training technique, not our claim by itself |
| [ThriftyDAgger](https://proceedings.mlr.press/v164/hoque22a.html) | Risk/novelty-gated human intervention under budgets | Human escalation and reducing operator burden already have direct precedents |
| [VoLoAgent](https://github.com/NVlabs/VoLoAgent) | VLM orchestration, monitoring, recovery and human interface | Adding slow diagnosis and a human button does not establish novelty |
| [Sentinel-VLA](https://proceedings.mlr.press/v306/li26fm.html) | Status monitoring with on-demand reasoning/recovery | Selective reasoning is already studied; inspect its full assumptions |

This table is a targeted review. ThriftyDAgger and Sentinel-VLA were inspected at official abstract level; VoLoAgent's official interface documentation was inspected. Full-method/code comparisons remain before final positioning. Also examine CheckVLA, B2FF, and relevant value-of-information/metareasoning work rather than assuming delay or sensing decisions are untouched.

**By 14 December:** write one page identifying the nearest method, exact missing capability, our concrete mechanism, its assumptions, and a falsifying experiment. Ask the supervisor to challenge that page. If it reduces to a combination of existing parts, revise the mechanism or narrow the contribution before scaling training.

## 4. What we predict, label, and choose

Keep four records distinct:

- **Task outcome:** completion, timeout, predefined terminal loss/constraint outcome, or infrastructure error.
- **Failure/precursor type:** missed grasp, slip, contact trap, stall, perception ambiguity, or another reproducibly defined mechanism.
- **Operating status:** the response requirement inferred from current/past observations.
- **Chosen response and verified outcome:** what actually happened after sensing, correction, diagnosis, or human assistance.

A missed grasp can precede eventual success. A failed continuation does not show that every recovery would fail. Several responses can be equally reasonable at one checkpoint; avoid forcing a unique status label when the evidence supports a tie or remains uncertain.

Proposed primary task endpoint: completion by the inherited deadline, with separate precursor and constraint annotations. The primary endpoint remains provisional until the executable protocol is frozen; it does not replace the five-status supervision model.

At a checkpoint, let `h` be deployable observation history, `B` the remaining budget, and `r` a fully specified response protocol:

```text
q_r(h, B) = P(task completes before the deadline | response r, declared downstream routine)
Delta_r(h, B) = q_r(h, B) - q_continue(h, B)
```

Measure each response's sensing/diagnosis duration, physical steps, and human waiting/active time. The selector uses predicted benefit, uncertainty, applicability, constraints, and these costs. Primary reporting shows completion versus human/compute burden directly; any weighted utility uses declared units and sensitivity analysis.

### Clock contract for the expanded scope

The existing Spatial pilot's 220-step horizon is an autonomous diagnostic reference, not automatically an adequate human-assistance deadline. At 20 Hz, 220 control intervals represent 11 seconds of simulated control time; a human's waiting/teleoperation time can consume that opportunity quickly.

Preserve the upstream-horizon comparison as a named reference. For the full five-status experiment, freeze both a total physical-control-step budget and an elapsed-time deadline after measuring clean execution, sensing, diagnosis, and operator response. If an assistance-inclusive horizon is required, give that same horizon to every controller, including always-continue, and report it as a modified supervision benchmark rather than standard LIBERO evaluation. No response receives a fresh clock.

Charge actual physical waiting/hold/queued actions to the control budget and actual sensing/compute/operator waiting to the elapsed deadline. Use measured delay replay when a simulator runs faster than real time; a paused simulator must not make thinking or human response free. Report measured end-to-end timing and the simulated delay convention separately. `B` in the value definition represents these remaining budgets, not an unpriced reset allowance.

The values are conditional on the specified downstream routine. A response that returns to a changing learned router has changing targets. Freeze the downstream routines during data collection, and validate the eventual recurrent controller end-to-end. Do not call fixed-tail labels exact optimal values of the final controller.

## 5. Response protocols that must be built

### S1: continue

Preserve official observation/action transforms, chunk semantics, policy identity, and randomness. This is both a controller response and the always-continue baseline.

### S2: obtain evidence

Define one actual bounded acquisition procedure before general active perception. Options to investigate include a bounded wrist-camera viewpoint probe, or repeated fresh measurements for a predeclared transient sensing disturbance. Choose using failure analysis and robot feasibility.

A static hold in a static scene is not automatically an information action. Use a matched pause/motion control and compare the use of fresh versus prior observations to identify information benefit separately from physical repositioning. Preserve sensor-process/RNG state in snapshots when adding observation corruption.

Specify frames acquired, allowed sensors, physical motion, duration, applicability, and the fixed downstream reassessment routine. No clean oracle image or hidden third camera is available only to our method. If the acquisition does not measurably help, redesign it; an unvalidated 'uncertain' button cannot support an S2 claim.

### S3: local correction

Choose two bounded strategy families after video review. Candidates are retaining the gripper command while retreating toward a recorded reachable waypoint, and release–retreat–retry when observable applicability supports it. They are candidates, not guaranteed safe or effective motions.

Define parameters, applicability masks, aborts, and verification. Physically step the simulator; never rewind objects/time as a deployed recovery. Keep the existing short hold as a control. Macro duration counts against the original deadline.

### S4: deliberate autonomous recovery

Start with an existing slow vision-language diagnoser selecting a structured strategy ID and bounded parameters from the same permitted library. Give it a declared context window and time budget. Reject invalid outputs through fixed validation rules. Its natural-language confidence does not constitute evidence of recovery success.

This tests strategy selection, not training a new general action policy or allowing unrestricted code generation. Compare it with the fast selector under matched sensing; separately test whether longer context contributes. Execute or account for its real response delay with the specified hold/queued-action behavior. Sleeping a paused simulator does not simulate delayed control.

Record proposed failure explanation as an auxiliary annotation. Judge the strategy by its executed outcome; explanations are not assumed causal or faithful.

### S5: human assistance

Define request, handoff posture/control, operator observations, allowed commands, response deadline, active intervention limit, and resumption. Human waiting and intervention consume the declared budgets. Record unavailable, declined, late, unsuccessful, successful, and reset/abandon outcomes separately.

Implement actual operator assistance on a small simulation subset when a practical interface is available, and then on the UR5. Sample some non-requested/ambiguous cases as well as requested ones, so missed opportunities are not invisible. A simulated expert may support scaling only under its own reported proxy assumptions; it is not measured human performance.

Start with a fixed, development-tuned escalation/abstention rule for S5 if human data are insufficient for a reliable human-value predictor. Never invent perfect-human probabilities to train a fifth head. Compare that rule with risk-based handoff and disclose which response values are learned.

A single-operator study can support operator-specific engineering evidence. Broader human-generalization claims would require broader evidence and are outside the initial target. An operator reset ends the original attempt rather than earning a recovery success.

## 6. Routing, transitions, and verification

Use estimates of nominal failure, per-response benefit, observation uncertainty, time, and applicability. A model that outputs five scores can be a baseline, but label construction and end-to-end outcomes must establish what those scores mean.

For the first integrated prototype, propose caps of one evidence-gathering event, one slow-diagnosis event, one autonomous physical recovery in total, and one human handoff per episode. These are development limits to prevent loops; tune/freeze them before final testing and apply them to relevant baselines. S4-selected physical motion consumes the same recovery allowance as S3.

S1 can jump directly to S5. S2 can return to S1 or select a recovery. S3/S4 resume only after a declared local verification check; completed-task success is still judged at the episode endpoint. Failed verification may escalate without another autonomous retry. Do not require a five-stage march.

Local verification should use executable observations, such as completing the motion without abort and checking expected robot/progress signals. Privileged simulator facts can audit verification, but must not silently drive the deployed router. Verification mistakes are an outcome to measure.

## 7. How the dataset will establish each distinction

### First study: whether the responses have value

Use at least four development tasks and multiple explicit initial-state indices. Review both nominal successes and failures. Construct two controlled condition families for the initial discrimination test:

1. **Evidence-limited:** a declared sensing condition under which additional admissible observation could help.
2. **Recovery-limited:** a physically visible deviation for which a correction or strategy change could help.

Include nominal controls, naturally occurring failures, and graded severity. The families are experimental manipulations, not oracle labels fed to the monitor. A sensor disturbance must not implicitly guarantee S2 is best, and an injected error must not be recoverable by construction without reporting that restriction.

Compare complete response protocols from common checkpoints: continue; hold; two local macros; acquire evidence and use a frozen reassessment routine; slow diagnosis and execute its selected macro. Human responses use a measured subset.

First estimate promising responses on one set of continuation seeds and confirm them on another. A hindsight maximum over the same few trials is an optimistic opportunity estimate. Track cases where continuing wins, a local macro wins, evidence helps, diagnosis helps, and all tested autonomous responses fail.

The important early test is whether S2 and S4 can be distinguished by outcomes, not whether a model reproduces our labels. If they cannot, revise their implementations or evidence conditions before training the full router.

### Corpus and split proposal

After the opportunity check, retain the earlier proposed 20-task Spatial/Goal manifest with task-disjoint 8 train / 4 validation / 8 test groups. Exact task IDs remain to be frozen. Existing Spatial tasks 0, 4, and 7 are development data.

Ten explicit initial-state indices and three condition profiles yield 240 train, 120 validation, and 240 final-test trunks. These are planning counts, not a power guarantee. Hold out disturbance parameters/severity and report monitor-task generalization separately from disturbance generalization. Do not call tasks unseen by the monitor unseen by the pretrained policy.

For the first automated labeling round, up to 100 training and 40 validation trunks, three checkpoints each, six responses including hold, and eight continuation seeds gives **up to 20,160 branches**. This replaces the previous four-choice/13,440-branch allocation. Measure throughput before committing; stage acquisition and diagnosis branches after their downstream routines are frozen.

The first operator pilot can use about 30–40 stratified checkpoint trials to establish interface feasibility and assistance variability. It is not a calibrated human-value model or a substitute for independent end-to-end evaluation. Use 16/32-seed confirmations for consequential automated comparisons where useful; preserve finite-sample counts and uncertainty.

### Data integrity

Keep all frames/checkpoints/branches from one source episode together. Preserve task grouping, and separate model fitting, threshold selection/calibration, and untouched final test. Recheck physics, observations, queued actions, histories, wrapper RNG, and policy features after extending the harness or changing host.

Store the five-status evidence vector, response protocol/version, predicted values and uncertainty, information acquired, diagnosis output, operator events, inherited deadline, source identity, seeds, actual durations, and verified outcomes. Report infrastructure errors separately with a fixed retry/exclusion rule.

## 8. Model plan and teacher/student option

**Starting baseline:** frozen policy/vision features plus proprioception, action summaries, history and remaining budget; compare an MLP with a one-layer LSTM, initially 128 hidden units. Add the actual new mechanism only after its claim is specified. No architecture size is presented as novelty.

Target outputs include continuation failure, outcome estimates for available responses, and uncertainty suitable for decisions. The same nominal risk can be associated with different preferred responses; useful supervision must include harmful interventions and cases where no tested correction works.

Policy-feature extraction is not implemented yet. Pin its implementation and verify equal actions under equal inputs/keys. Include acquisition, feature extraction, data transfer, and diagnosis overhead in deployment latency.

The two A800s allow an expensive offline teacher, frozen VLM diagnosis, and broad branch collection. Start with structured probability/preference targets grounded in executed outcomes. A teacher may use richer current-state information for training, but the student must act on deployment inputs alone; measure the learnability gap.

Mandatory teacher check: same student/data directly supervised by verified outcomes versus distilled student. Keep teacher/student learning only if it improves held-out prediction or decisions. Full Fast-ThinkAct-style latent planning, GRPO and an action-model retraining pipeline remain optional extensions; they are not needed to implement all five statuses.

## 9. Baselines, primary outcomes and ablations

### Controllers

- Always continue.
- Development-tuned fixed escalation ladder with the same response options.
- Risk/uncertainty thresholds selecting competitive responses, including human help.
- Always use the slow diagnoser when an anomaly is flagged, within the same budget.
- Matched-capacity direct response-value learner.
- Proposed learned escalation mechanism.

Use ACC/SAFE-style signals as failure-prediction baselines and include rate-matched random triggering where it addresses selectivity. Implement the closest feasible published controller/adaptation in the shared setting; document changed assumptions rather than treat incomparable published numbers as a baseline.

### Primary full-system evidence

Plot and tabulate task completion against **human active time, human request rate, slow-diagnosis calls/time, and total execution time**. Report clean-task degradation, constraints/aborts, autonomous recovery counts, sensing cost, and success without human assistance.

A lower request rate is not an improvement if it simply abandons more tasks. Claims of reducing burden at matched completion need a predeclared completion margin and uncertainty supporting that comparison. Otherwise report the observed trade-off honestly. Do not hide the result in a single weighted utility.

### Prediction and per-status evidence

Report nominal-risk AUROC/AUPRC with prevalence, Brier/reliability curves, episode-level false interventions, and early-warning time at matched operating points. Compare an elapsed-time-only baseline to expose timeout-length shortcuts.

For S2, show the effect of obtaining and using new information. For S3, show macro rescue/harm. For S4, show strategy quality after charging diagnosis time. For S5, show request timing, human waiting/active time, missed opportunities on the sampled controls, outcomes, and resets separately. Status accuracy against arbitrary rule labels is secondary.

Use paired episode analyses and task-grouped uncertainty, reporting the limited number of task clusters. Fix practical effect/degradation margins after development results and before final testing. Do not pool correlated branches into an inflated effective sample size.

### Essential ablations

Remove evidence gathering; remove deliberate diagnosis; replace learned human routing with a tuned risk threshold; risk-only versus response-benefit targets; direct supervision versus distillation if used; remove the proposed new mechanism; and match time/context to distinguish information benefit from extra computation or movement. Three training seeds are a target for learned main methods, not a reason to select only the best run.

## 10. Revised schedule and realistic human effort

| Period | Deliverable | Decision to proceed |
| --- | --- | --- |
| 12–14 Dec | Accepted statuses turned into response contracts; one-page contribution and falsifier | A concrete research distinction, not only a taxonomy |
| 15–21 Dec | Independent failure analysis; S2 acquisition protocol, two local macros, and structured S4 diagnosis tested; cluster benchmark | Useful response differences and a workable S2/S4 distinction |
| 22–28 Dec | Five-status router skeleton and event logger; operator request/interface prototype; first labeled corpus and direct baselines | Real response protocols, reproducible splits, no assumed human rescue |
| 29 Dec–4 Jan | Train and evaluate proposed router; teacher check if justified; small operator pilot | Meaningful held-out benefit over fixed/risk-based escalation |
| 5–10 Jan | Integrated simulation comparison, core ablations and full draft | S1–S4 quantitatively tested; S5 request path plus measured pilot explicitly scoped |
| 11–17 Jan | Reproduction, final simulation plan, human protocol and UR5 preparation; supervisor review | Clear claim, evidence gaps, and hardware readiness |
| 18–31 Jan, conditional on access | Clean UR5 policy, response implementations, and measured human takeover; end-to-end trials | Physical interventions and handoffs actually work |
| 1–14 Feb | Held-out full-system simulation/hardware evaluation and targeted robustness | Completion/resource trade-offs and limits established |
| 15–21 Feb | Complete manuscript, videos and reproducibility material; supervisor/coauthor review | Claim-to-evidence audit passed |
| 22–28 Feb | Resolve material review issues and finalize the selected journal format | Stable, author-approved submission package |
| 1 Mar target; 15 Mar buffer | Journal submission | Supported original contribution and complete evidence |

### First-month effort at a 100-hour midpoint

Definitions/novelty 10 h; response development 18 h; data/cluster integrity 14 h; predictor/router 16 h; comparisons/analysis 14 h; operator interface/protocol 8 h; writing 8 h; contingency 12 h. Total 100 h over roughly four weeks.

At 20 h/week, reduce optional teacher complexity and the first corpus breadth before reducing rigor. The full five-status architecture remains the scope; quantitative coverage expands through February. By 10 January, the target is a functioning prototype, first defensible comparison, and complete draft, not a claim that hardware/human evidence is already finished.

### Stop/revise checkpoints

- **14 Dec:** if no distinct mechanism can be defended against closest work, rewrite the contribution before scaling.
- **21 Dec:** if sensing and slow diagnosis do not offer distinct useful outcomes, fix the response protocols/conditions; do not train a five-class label imitator.
- **4 Jan:** if a tuned fixed ladder or direct value learner explains the result, simplify the method or identify the actual missing capability. Remove an unhelpful teacher.
- **10 Jan:** review the complete draft and evidence with the supervisor. Keep unsupported statuses visible as evidence gaps, not claimed successes.

A negative result can be scientifically useful, but a small failed pilot is not automatically a journal paper. Narrowing or changing the contribution early protects the remaining time.

## 11. Hardware, human evaluation and compute

Prepare the RGB/proprioceptive/action interface and logging before access. A ready UR5 setup does not automatically imply a benchmark policy transfers. First measure clean task competence, then bounded corrections, evidence acquisition, slow selection, and actual takeover.

Initial hardware scope: two task families, nominal and one controlled disturbance condition, and a small controller set (for example continue, fixed escalation, risk-based escalation, proposed). Around 15 evaluated trials per cell gives 240 trials for this design; it is a planning allocation, not enough to guarantee small-effect conclusions. Pilot timing/variance determine final feasible counts. Report development trials separately.

Interleave/randomize controller order, match setups/disturbances, and record all failures, resets, operator waiting and active time. Exact counterfactual replay is unavailable on hardware. Operator-specific results are not a general human study. If clean policy integration consumes the first hardware week without reliable execution, simplify the physical tasks rather than spend February rebuilding the entire stack.

Use the 5080 for interactive development and a consistent local latency reference; use each A800 for independent serving/generation/training jobs initially. Two GPUs are not automatically a single 160 GB allocation. Benchmark scheduler limits, CPU/RAM, rendering and storage before extrapolating throughput. Port environments through pinned code/configurations rather than copying virtual environments. Keep the unrelated service on port 8765 untouched.

## 12. Paper structure and what makes the effort worthwhile

Working title: **Predicting Failure and Choosing Assistance for Frozen Vision–Language–Action Policies**. Name a new mechanism only after evidence supports it.

The paper should contain: a precise decision problem and information-access model; a reproducible learned escalation mechanism; per-response outcome supervision; a full-system comparison against strong rules/direct learners; explanation through status-specific ablations; and measured physical/human evidence within the declared scope.

Planned exhibits: five-status response diagram; examples contrasting evidence and recovery deficits; main completion-versus-assistance curves; sensing/local/slow/human ablation table; risk/timing calibration panel; hardware results and outcome videos. Each number traces to a versioned manifest and analysis output.

Preserve scripts/configurations, model identities, response contracts, splits, labels/counts, analysis, selected raw evidence, and monitor weights. Publish the actual limits, including ineffective strategies. Online memory growth, continual learning, open-ended recovery generation, multi-operator generalization and large-scale policy retraining remain outside the initial paper.

This is worth sustained effort if we can show a useful decision capability that the nearest existing method lacks, demonstrate it beyond curated examples, and explain why simpler alternatives do not suffice. The five statuses give the study structure; those tests provide the scientific value. Hardware or a more complex model cannot substitute for them.

## 13. Journal route

Select a provisional venue with the supervisor by 10 January, then confirm it after the main evidence is known.

- **IEEE Robotics and Automation Letters:** an ambitious option for a concise, distinct method with convincing robotics evidence. Current official guidance allows six pages plus up to two extra pages and accepts submissions throughout the year. Its review timeline is not a route to guaranteed acceptance by March. [Author guidance](https://www.ieee-ras.org/publications/ra-l/ra-l-information-for-authors/), [FAQ](https://www.ieee-ras.org/publications/ra-l/faq/).
- **Robotics and Autonomous Systems (Elsevier, ISSN 0921-8890):** a possible fit for a fuller experimental autonomy/control contribution. The publisher describes a scope including computational and experimental aspects of autonomous systems. No acceptance speed is assumed. [Publisher](https://shop.elsevier.com/journals/robotics-and-autonomous-systems/0921-8890). Its detailed author guide was not retrievable during this planning session and must be checked before choosing its format.

Neither venue is treated as an automatic fallback for insufficient novelty. The practical goal is a legitimate, author-approved journal submission in March, with a manuscript strong enough to defend. A preprint can accompany the process under the chosen venue's rules; it is not the same as being under journal review. Submission itself is a later explicit action after the manuscript and authors are ready.


## 14. The next work block and daily record

1. Review the raw pilot rescue/harm clips and annotate mechanism, visible evidence, and plausible response. The clips are now copied and an initial review is recorded in `pilot_video_review_2026-12-12.md`.
2. Write the five response contracts, including acquisition/diagnosis durations, applicability, verification, and actual operator scope.
3. Complete the one-page novelty/falsifier comparison, now including human gating and on-demand reasoning prior work.
4. Inspect the university allocation and measure a small render/inference/branch job.

Next deliverable: executable response definitions and an opportunity-test manifest, not another large blind upward-retraction experiment.

Use `~/misc/progress/YYYY-MM-DD.md` in Asia/Singapore. Record verified work and run paths, status implementation/validation coverage, decisions, blockers, and the next three priorities. No automatic scheduled updates have been configured. Update this roadmap when evidence changes; retain earlier saved versions and experimental logs.

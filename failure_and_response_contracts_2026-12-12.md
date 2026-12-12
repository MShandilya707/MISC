# Failure definitions and five response contracts

Draft 1 - 12 December 2026, Asia/Singapore. Day 2 protocol proposal for discussion and implementation. This makes the decision problem concrete; it does not claim that the candidate sensing or recovery actions have been validated. Companion to the experimental specification and December supervisor brief.

## 1. Question and scope

**Can a monitor predict failure under continued frozen-policy execution, and choose whether to gather evidence, correct locally, deliberate, or request a human, improving completion at a comparable assistance burden?**

Frozen pi0.5 and LIBERO remain the development platform. All five responses remain in scope. First validate their meaning and useful effects; then collect learning labels. The existing pilot is development evidence, not a labeled five-status dataset.

## 2. Define the outcomes before training

Let the task's unmodified success predicate be G(s), the remaining physical-step budget be b, and the remaining elapsed-time budget be d. The simulator predicate is an offline audit label, not an input available to the deployed monitor.

| Term | Operational definition | What it does not imply |
| --- | --- | --- |
| Task success | The benchmark's success predicate becomes true within both declared budgets; save its first true step and time | That a motion merely looked correct, or that no intermediate mistake occurred |
| Task failure | No task success before a budget expires, or a separately declared terminal failure occurs first | Physical impossibility of recovery |
| Intermediate error | An observable event such as a missed grasp, loss of a held object, or incorrect placement; annotate with a stated evidence rule | Automatic episode failure |
| Failure precursor | Current/past evidence predictive of later failure under continuation | A confirmed physical error or certain future failure |
| Uncertainty | Insufficient support for a reliable prediction/choice, from an explicitly tested uncertainty measure | Failure probability close to 0.5, by itself |
| Response-relative recoverability | Probability of task completion after a specified response and continuation, from the current checkpoint and remaining budgets | A timeless property of the scene |
| Autonomous recovery unsupported | The tested feasible autonomous options have insufficient evidence of useful completion within the budgets | That every possible autonomous policy would fail |
| Human assistance required by our controller | The controller's declared escalation rule chooses an available human protocol | Proof of physical irrecoverability or guaranteed human success |

An infrastructure exception, disconnected policy server, corrupt checkpoint or invalid simulator state is an **invalid execution**, counted and reported separately. Do not turn software faults into manipulation-failure labels or silently exclude method-triggered faults. For example, a router that repeatedly sends invalid commands has an operational failure that must appear in its results, even if the rollout cannot provide a clean manipulation label.

For the initial LIBERO study, deadline expiry is the primary failure endpoint. Do not invent an early terminal rule from a bowl appearing misplaced. A dropped object remains a potentially recoverable intermediate error unless a predeclared task boundary makes it terminal. Protective limits and operator stops are separately logged; the initial simulation endpoint is task completion, not a validated safety guarantee.

Preserve the official predicate for benchmark comparisons. Extra stability, release or dwell checks may be secondary diagnostics; changing the primary success rule creates a modified benchmark and must be declared. The pending goal-inspection script checks why the saved predicate was false, not whether a new rule would make the clip successful.

## 3. Numerical targets and status assignment

For the available observation history h and remaining budgets B=(b,d,assistance allowances), estimate:

`q_r(h,B) = P(success before the deadline | execute response protocol r, then its fixed downstream routine)`.

Initial outputs are `q_C`, `q_O`, `q_R1`, `q_R2`, and `q_D`; `p_fail = 1 - q_C`. A measured `q_H` is optional after adequate operator data. With insufficient human data, use a disclosed escalation rule and report its outcomes instead of learning a fictitious human value.

Store `(successes, trials)` for every checkpoint-response cell, alongside individual outcomes and costs. Three stochastic trials are not a reliable probability estimate. Paired rescue and harm are useful diagnostics; predictive calibration and episode-level uncertainty require broader data. Distinguish variation across policy samples, initial states, tasks and operators.

Among feasible responses, compare predicted completion and declared assistance costs. A development router may use a score `q_r - lambda_r * cost_r`, with coefficients and thresholds tuned only on development data. Resource preferences are policy choices, not probabilities. Time already reducing completion through the deadline must not be charged again as an unexplained duplicate penalty. Report completion/cost curves, not just one convenient weighted score.

| Preferred justified response | Operating status | Supporting quantity |
| --- | --- | --- |
| C: Continue | S1: On track | Continuation remains competitive with available assistance |
| O: Acquire evidence and reassess | S2: Needs evidence | Expected downstream benefit of an actual observation protocol |
| R1 or R2: Direct bounded correction | S3: Locally recoverable | Supported benefit of that particular correction over continuation |
| D: Deliberate and select a strategy | S4: Needs deliberate recovery | Expected benefit of invoking the specified slow selector after its latency |
| H: Request and execute operator protocol | S5: Needs human assistance | Measured human value if available; otherwise explicit escalation/availability rule |

These are controller decisions, not mutually exclusive physical truths. Two responses can be tied or statistically indistinguishable. Preserve that ambiguity in training/evaluation; do not force a confident five-class label from the best of a few samples. Low confidence alone does not establish that sensing helps, and high failure risk alone does not establish that a human helps.

For the first response dataset, each response ends in a fixed frozen-policy continuation without a second intervention, except that O contains one specified reassessment/selection. D selects one allowed correction and then continues. This avoids circular labels. Full-system routing is evaluated separately: fixed-tail branch values are not exact values of an unrestricted recursively escalating controller.

## 4. Shared response contract

Each versioned response must declare: admissible input; applicability and abstention rule; concrete action/sensing sequence; controller frame and units; step/latency cap; gripper behavior; verifier; downstream routine; and timeout/error behavior. Log these fields and the complete action trace.

Runtime inputs: instruction, past/current permitted camera images, proprioception, prior actions/policy outputs or measured features, budgets and response availability. No simulator object poses, contacts, success predicate, future video, or branch outcomes enter the deployed selector. Offline state/contact labels are for diagnosis and evaluation. Every comparator receives the same admissible information and action library.

First integration caps: one evidence acquisition, one slow call, one autonomous physical correction total, and one human handoff per episode. These are proposed scope limits. Protective stopping can interrupt any response. No response resets either deadline.

### C - Continue (S1)

Execute the unchanged frozen policy using the recorded action-chunk/replanning configuration. Preserve the pending action queue and policy sampling protocol at a decision checkpoint, or explicitly declare and match any flush across branches. Record task success, costs and eventual failure. A low-risk prediction is not a guarantee of safe execution.

### O - Evidence acquisition plus reassessment (S2)

Candidate: a bounded wrist-camera viewing motion, followed by fresh wrist and external images and one frozen reassessment routine. Admit it only when the measured current state and the approved motion envelope support the movement. An uncertain grasp/contact state requires abstention or a separately validated viewing trajectory; do not blindly retract a possibly loaded gripper. Keep the gripper command explicitly defined.

The new images must actually enter the reassessor and any declared policy restart. Extra copies of an unchanged image and access to a camera already available are not automatically new information. If no useful and feasible viewing motion can be established, O remains an unvalidated response rather than being renamed 'hold'.

Controls: (1) duration-matched hold; (2) identical viewing motion while withholding its new images from the reassessor, with policy observation handling matched; (3) same fresh images given to a simple selector. This separates the monitor's information benefit from mechanical motion, delay, and the frozen policy's use of a new view. If withholding monitor images still changes policy inputs, state explicitly that the contrast isolates monitor information only. Match the selector/action library and audit the resulting physical states.

The first O downstream routine chooses C, R1 or R2 once, without another O, D or H. Fix its implementation before generating O labels; version and regenerate labels if it changes materially.

### R1 - Withdraw and retry approach (S3 candidate)

Intended condition: failed approach/extraction with evidence that the object is not securely held and a validated withdrawal direction exists. Sequence: explicitly release if the contract requires it, withdraw along a calibrated direction, then hand control back to the frozen policy with a fresh observation. Reject while carrying an object or where release/withdrawal is unsupported. This is a candidate for the repeated drawer-approach pattern, not a validated drawer solution.

The normalized upward action in yesterday's pilot is not R1's final implementation. Specify physical displacement, controller/action limits and orientation behavior after calibration. Log the observed displacement and contacts offline. Verification checks whether the intended clearance/re-approach occurred and whether completion followed; completing the macro alone is not recovery success.

### R2 - Correct placement approach (S3 candidate)

Intended condition: evidence of a held object and a target-placement approach error. Candidate sequence: maintain grasp, move within a calibrated placement corridor, and resume the frozen policy for placement/release. Target information must come from permitted visual estimates, never simulator ground truth at runtime. Abstain if grasp, target or corridor cannot be supported.

This candidate is conditional on the pending predicate/geometry inspection: the failed stove branch does not yet establish misalignment, contact loss, or the correction needed. If the visual estimator or corridor cannot be made reliable within the December budget, replace the candidate with another observed failure-specific strategy. Record the replacement and rerun its opportunity test. Do not claim two effective strategies simply because two macros exist.

### D - Deliberate strategy selection (S4)

Use a pinned existing slow vision-language model with the same available observation history, instruction and budgets. Require structured output: supported hypothesis, chosen strategy ID from {C,R1,R2}, applicability evidence and abstention. Validate the schema and action feasibility before execution. No unrestricted code generation, hidden simulator state, or extra recovery action library.

The slow model selects; it does not provide ground-truth failure labels. Execute and verify its selection. Invalid output, timeout or unsupported applicability triggers the declared fallback, with all elapsed time charged. Compare D against the fast selector, fixed rules and a simpler classifier using the same strategies and information. D only earns a distinct role if its measured net benefit survives those comparisons. It may be useful despite imperfect confidence, or unnecessary despite fluent explanations.

### H - Human handoff (S5)

Notify an available operator with instruction, live permitted views, current budgets and the assistance request. Enter a prevalidated wait behavior whose definition depends on whether the robot is carrying an object; 'zero action' and 'open gripper' are not universally safe waits. If no wait behavior is established, do not run the physical handoff protocol.

Proposed operator scope: bounded Cartesian delta-pose and gripper commands through the same controller limits, followed by explicit return to autonomy or a recorded stop/reset. Log request time, operator availability, acknowledgement, first action, active control time, actions and final outcome. Deadline expiry or unavailable operator does not count as rescue. Reset is an unsuccessful attempt plus restart, not recovered continuation.

For initial simulation development, one trained operator is acceptable for interface feasibility, with that limited scope disclosed. A typed diagnosis alone does not validate physical takeover. Operator/attempt ordering and repeated exposure must be logged. No general human-performance claim follows from a small single-operator pilot.

## 5. Timing, verification and label integrity

Retain the 220-step Spatial run as the autonomous reference. For the full assistance benchmark, first measure control/inference, observation, slow-call and operator timing, then predeclare a shared physical-step cap and elapsed deadline for every controller. Do not pick numerical caps to make a favored route succeed.

Separate simulated physical time, measured compute/communication latency and human waiting/active time. Declare the supported overlap: for example, whether a pending action chunk executes or a wait controller runs during diagnosis. Include the same policy in every comparator. For physical latency tests advance the simulator under that behavior rather than pausing the world for free thought. Also report wall-clock generation time separately; offline branch generation time is not itself an episode's deployed latency.

Verification has two records: a runtime verifier using admissible observations, and an offline auditor using the true predicate, named poses and contacts. An offline success flag cannot silently act as a perfect deployment verifier. Measure false verification and resulting harm. At full-system evaluation, store every escalation, abstention and fallback, not only successful interventions.

Use the audited complete snapshot protocol for any new physics continuation. The pending legacy-state geometry inspector is only a static diagnostic and must not become the branch restore method. Re-audit snapshots/RNG/observation equality when adding observation noise, new features, queues or asynchronous calls.

## 6. Opportunity tests and decisions before scale-up

Existing pilot tasks and source states remain development data. Start on independent initial states of the development tasks, not the untouched final test partition. A small response-opportunity pilot is for fixing procedures, not proving efficacy or selecting only favorable checkpoints.

| Test | Evidence needed to keep the implementation | If absent |
| --- | --- | --- |
| Exact endpoint | Goal checks explain saved success/failure and reconstructed views are consistent | Repair logging/interpretation before assigning mechanism labels |
| R1/R2 | Valid applicability and useful rescue without unacceptable clean-task harm across more than one selected state | Revise the strategy or applicability; do not scale labels |
| O | Decisions improve when its actual new information is used, beyond matched motion/wait controls | Redesign sensing/conditions; do not equate uncertainty with a useful peek |
| D | Better permitted choices after measured latency, versus simple matched selectors | Keep a negative result; simplify the implementation rather than force a distinct slow state |
| H | Measured request-to-action delay, feasible takeover and actual outcome records | Treat as interface-only evidence, not validated recovery |

Freeze response versions, data partitions and primary metrics only after these tests. Performance gates and statistical margins must be declared before the confirmatory comparison; no positive efficacy claim follows from this protocol document.

## 7. Candidate contribution and falsifier

Working mechanism: one compact temporal representation predicts nominal failure and each fixed response's completion outcome; a budget-aware router decides whether extra observation or slow selection is worth invoking before choosing a physical response or requesting help. Train on executed response outcomes rather than teacher prose. Use explicit availability/applicability masks and report prediction uncertainty separately from cost preferences.

This is a concrete baseline implementation plan, **not yet a defensible novelty claim**. Multi-head prediction, expected utility, counterfactual branches, human gating and teacher-student compression are established ingredients. The potential contribution is demonstrating and learning useful separation between evidence acquisition and costly strategy selection within one verified assistance decision problem. The nearest-work analysis in the roadmap remains necessary; five statuses alone add no methodological originality.

Main falsifier: with the same information, actions and budgets, a tuned risk/uncertainty router or direct response-value learner matches the proposed completion-versus-assistance trade-off on held-out episodes/tasks. If so, the stronger mechanism claim is unsupported. Additional falsifiers: O has no information-specific benefit, or D gives no net benefit beyond a simple selector. Do not hide either by replacing them with oracle decisions.

By 14 December, present the question, contracts, closest-work gap and this falsifier to the supervisor. The brief can be complete as a December research plan while the originality and efficacy hypotheses remain explicitly open.

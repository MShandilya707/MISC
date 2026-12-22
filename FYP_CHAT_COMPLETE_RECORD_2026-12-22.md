# FYP conversation record and technical handoff

Prepared for Mayank Shandilya on 22 December 2026 (Asia/Singapore).

This is a detailed consolidated record of this conversation: research direction, decisions, results, failed attempts, infrastructure, publication planning, side requests, and the current next step. It is not a verbatim chat export. Some earlier assistant messages are unavailable in the visible history; this record uses the available conversation and the project's saved notes rather than inventing missing wording. Exact terminal logs and machine-generated reports remain the source of truth for numerical claims.

Passwords, gateway access tokens, and private authentication material are intentionally omitted. Commands use placeholders where those values would otherwise appear. This file belongs in the MISC project repository; do not add credentials to it.

## 1. Where the project stands now

The project studies **failure prediction and intervention selection for a frozen vision-language-action policy**, initially using pi0.5 and LIBERO. The intended supervisor chooses among continuing, acquiring evidence, applying a bounded correction, deliberate autonomous diagnosis, and human assistance.

The current university machine provides **one NVIDIA A100-SXM4 80 GB**, not the two A800 GPUs discussed earlier. The user reported that its policy environment and JAX GPU computation passed, followed by a pi05 model inference test in which three same-input/same-key calls agreed.

**LIBERO installation and camera rendering on the A100 have not yet been reported as passing.** The prepared simulator installer is the immediate next step. No new-host closed-loop task evaluation, fault screen, trained failure predictor, five-status controller, or recovery-efficacy result has been established.

The most recent actual error was a shell mix-up: Windows PowerShell proxy commands were pasted into the remote Linux Bash shell. Bash printed `=: command not found` and a syntax error near `&`. Those commands need to run in a local Windows PowerShell tab; the simulator installer runs in the remote Linux terminal.

### Current evidence ledger

| Item | Status | Scope |
| --- | --- | --- |
| Earlier aav-sim policy and cameras | Previously working | Historical RTX 5080 host |
| Corrected checkpoint audit | 17/17 selected replays matched | Historical host and tested states |
| Fresh-process replay | 17/17 matched; reported zero qpos/qvel error | Historical host; recorded continuations |
| Initial intervention pilot | Completed; interventions sometimes rescued and sometimes harmed | Small correlated development sample |
| Independent nominal episodes | 4 early + 16 later episodes all succeeded | Tasks 4 and 7, initial states 1–10 |
| Motion and hold probes | Repeatable selected probes; state-dependent drift remains | Short development probes |
| Gripper-dropout failure screen | Blocked before useful fault outcomes | Historical policy reference/session mismatch |
| A100 SSH and project transfer | User reached remote shell and imported code | New allocation |
| A100 download route | User reported PyPI HTTP 200; later installs/downloads proceeded | Laptop proxy plus SSH reverse forward |
| A100 JAX GPU/environment | User reported pass | Policy environment |
| A100 pi05 inference | User reported pass; three calls agreed | Synthetic inputs and one live model process |
| A100 LIBERO cameras | Pending | Installer prepared |
| Learned monitor, calibrated response values, useful recovery library | Pending | Research work still required |
| Defensible novelty claim | Unresolved | Candidate mechanisms and comparisons identified |

## 2. Goals, constraints, and expectations

Mayank wants an FYP that is worth the research effort and can support a defensible paper. He repeatedly emphasized novelty, limited time, and the need to avoid spending weeks on a generic pipeline without a contribution.

Agreed central focus: **predict failure and compare/select different recovery or assistance strategies**. The design should not collapse immediately into a single recovery macro or a binary failure alarm.

Available focused work time was stated as **20–30 hours per week** through mid-January. University GPUs require access coordination; access interruptions delayed progress. A new allocation became available roughly a week later than hoped.

Earlier planning targets were:

- A complete December brief for the professor by **14 December**.
- Start writing the interim report from **15 December**, alongside experiments.
- A working simulation system and first full draft around **10 January 2027**.
- Expected UR5 access in mid-January, subject to confirmation.
- Final experiments and manuscript refinement during February.
- Aim for journal submission around **1 March**, with a proposed buffer through **15 March**.

These were targets, not completed milestones. The conversation does not confirm that the professor brief was sent, that the interim report was started, or that robot access was booked. The compute delay means the schedule needs rebaselining against actual throughput. A positive result or paper acceptance was never established or guaranteed.

The user also asked whether to work for one hour immediately or five hours the following day, then proceeded with short work blocks. The latest active block is a **30-minute sprint**, aimed at installing LIBERO and testing cameras, with the last five minutes reserved for a handoff.

## 3. Origin of the idea and accepted architecture

The project source idea is `Mayank-Idea.md` in Experimental AAV Stuff. Its concepts include a frozen VLA, fast monitoring, a slower diagnoser, evaluating recoverability/assistance, executing permitted responses, and verifying outcomes.

The source vocabulary includes `continue`, `recover_k`, `re-observe`, `ask-human`, and `abandon`. The user requested four or five statuses spanning safe continuation to human intervention. Five distinctions were accepted, with autonomous recovery split between a known local correction and deliberate strategy selection.

### Five operating statuses

| ID | Working name | Interpretation | Response |
| --- | --- | --- | --- |
| S1 | On track | Available evidence justifies continuation | Continue the frozen policy and monitor |
| S2 | Uncertain / needs evidence | A reliable decision needs additional information, and obtaining it is feasible | Acquire bounded additional evidence, then reassess |
| S3 | Locally recoverable | A particular bounded correction has supported benefit | Execute the correction, verify, and resume |
| S4 | Needs deliberate autonomous recovery | A fast correction is not adequately supported, but a slower selector may help | Invoke bounded diagnosis/strategy selection, execute and verify |
| S5 | Needs human assistance | Available autonomous responses are insufficiently justified within the operating constraints | Enter the declared handoff behavior and request assistance |

Important distinctions:

- These are justified controller decisions, not five arbitrary bins on a scalar risk score.
- S2 concerns an information deficit; S4 concerns diagnosis or strategy-selection capability. Both needs may coexist.
- They are an escalation spectrum, not a compulsory sequence. S1 may jump directly to S3 or S5.
- S1 does not certify physical safety. S5 does not prove physical irrecoverability.
- Protective stopping is separate from all five statuses.
- Abandonment, scene reset, human takeover, and autonomous task completion need separate outcome labels.
- Completing a recovery macro is not sufficient evidence that recovery succeeded.
- A request for a human is not counted as a successful human rescue.

## 4. Defining failure before training a predictor

The user correctly challenged the early recovery pilot: before claiming recovery, define failure, recoverability, applicability, and conditions. The pilot was useful as a harness/response probe, but could not substitute for those definitions.

| Term | Working operational meaning |
| --- | --- |
| Task success | The benchmark's unmodified goal predicate becomes true within declared budgets |
| Task failure | No success before a budget expires, or a separately declared terminal condition occurs first |
| Intermediate error | An event such as a missed grasp, slip, or misplaced object that may still be recoverable |
| Failure precursor | Present/past evidence predictive of later failure under continuation |
| Predictive uncertainty | Insufficient support for a reliable prediction or decision under a tested uncertainty measure |
| Response-relative recoverability | Completion probability after a specified response and downstream routine, with the current remaining budget |
| Autonomous recovery unsupported | Tested feasible autonomous options lack sufficient evidence of useful completion |
| Human assistance required by the controller | The declared escalation rule chooses the available human protocol |
| Invalid execution | Infrastructure failure, corrupt state, server disconnect, or another execution defect requiring separate reporting |

Failure is not synonymous with irrecoverability. A failed continuation does not imply every possible recovery would fail. Even all tested responses failing does not prove physical impossibility under every policy.

For the initial LIBERO study, deadline expiry is the main task-failure endpoint. Do not turn an apparently displaced bowl into an early terminal failure without a predeclared boundary. Preserve the official success predicate for benchmark comparisons; release, dwell, and stability checks can be secondary diagnostics.

Keep four records distinct: task outcome; failure/precursor type; operating status; chosen response and verified response outcome. Infrastructure faults are not manipulation-failure training labels. Method-triggered invalid actions must still appear in operational results rather than being silently excluded.

## 5. Converting the words into predictor outputs

For deployable observation history `h`, remaining budgets `B`, and a versioned response `r`:

```text
q_r(h, B) = P(task success before the deadline |
              response r followed by its declared downstream routine)

p_fail(h, B) = 1 - q_C(h, B)
Delta_r(h, B) = q_r(h, B) - q_C(h, B)
```

Proposed outputs include `q_C`, `q_O`, `q_R1`, `q_R2`, and `q_D`. A learned `q_H` is optional only after adequate actual operator data. Until then, human escalation uses a disclosed rule and measured outcomes rather than an invented success probability.

The monitor should also account for uncertainty, response applicability, remaining deadlines, measured latency, and response availability. Status is derived from a supported choice among responses, not trained from our own arbitrary five-threshold rule.

At each checkpoint-response cell, retain individual outcomes and `(successes, trials)`. Three policy samples are not a trustworthy calibrated probability. Preserve ambiguity when responses tie or evidence is weak. Uncertainty alone does not show sensing will help; high failure risk alone does not show a human will help.

For initial branch labels, fix the downstream routine: a correction returns to frozen-policy continuation without an unlimited recursive series of further corrections. The complete adaptive router needs separate end-to-end evaluation. Fixed-tail branch values are not exact optimal values of an unrestricted controller.

### Runtime information and privileged auditing

Permitted runtime information: instruction, current/past camera images, proprioception, prior actions or policy outputs, allowed derived features, budgets, and response availability.

Simulator object poses, contacts, success predicates, future frames, injected-fault flags, and branch outcomes are offline auditing/labeling information. They must not leak into a deployed predictor or be provided only to the proposed method.

## 6. Monitor choice and teacher–student distillation

The discussion favored a lightweight temporal monitor rather than starting by training a new large action model. Candidate components include frozen visual/policy representations, proprioception and recent action history feeding a small temporal model such as an LSTM or compact transformer with failure/response-value outputs.

**No final monitor architecture, size, feature set, or validated frequency was established.** The source idea's fast-monitor frequency and architectural examples are design references, not measured results from this project. Select the first baseline after data availability and end-to-end timing are known.

The user asked whether Fast-ThinkAct's teacher–student approach would help. The working answer is: it may compress useful slow diagnosis into a fast student, but it is optional and cannot create novelty by itself. A teacher's explanation/confidence is not ground truth. Prefer executed and verified outcome supervision, and compare distillation against the same student trained directly on the same outcomes/data.

Extra GPU capacity enables larger teachers or more collection, but does not resolve weak labels, ineffective responses, or an unclear research question. The earlier availability discussion mentioned two A800 80 GB GPUs; the inspected allocation actually exposes one A100 80 GB.

## 7. Response contracts and budgets

Each versioned response needs: admissible inputs; applicability and abstention; concrete actions; frame and units; gripper handling; step/time caps; verifier; downstream routine; timeout/error handling; complete requested/applied action logs.

| Response | Proposed meaning | Main condition or control |
| --- | --- | --- |
| C | Continue unchanged frozen-policy execution | Preserve chunk/replanning and pending-action semantics |
| O | Obtain useful new evidence, then make one fixed reassessment | Compare with matched pause/motion and with withholding new evidence |
| R1 | Bounded withdrawal/retry when not securely carrying an object | Calibrated direction, explicit gripper behavior and applicability |
| R2 | Bounded placement correction when grasp/target/corridor are supported | Runtime target estimates use permitted observations |
| D | Slow diagnoser chooses a permitted structured strategy | Same information/library, charged latency, invalid-output handling |
| H | Defined human request/takeover protocol | Measured availability, waiting time, active time, action scope and outcomes |

R1 and R2 are candidates, not two demonstrated effective skills. Replace a candidate if failure analysis does not support it; do not claim an effective library merely because two macros exist. The early upward-retract pilot is not the final R1 implementation.

A static pause is not automatically an evidence-acquisition action. If a viewing motion helps mechanically, separate that effect from the benefit of supplying its new images to the decision-maker. A clean oracle image or hidden camera cannot be exclusive to the proposed method.

Proposed integration caps: one evidence acquisition, one slow call, one physical autonomous correction total, and one human handoff per episode. These are scope limits to validate, not already tested optimal choices.

### Time and cost accounting

The user asked whether a cost function would be needed: yes. Distinguish the predictor's training loss from the controller's decision objective.

An initial development score can compare completion and declared costs, for example `q_r - lambda_r * cost_r`, or expected task-failure cost plus assistance/compute/operator effort. Coefficients are preferences, not probabilities; choose them on development data and show sensitivity/trade-off curves.

Charge physical actions/waiting to control-step budgets and sensing, computation, diagnosis, and operator waiting to elapsed-time budgets. No response receives a fresh clock. Do not double-charge time without explaining it if the deadline already reduces predicted completion.

The old Spatial reference horizon was 220 steps at 20 Hz, or 11 seconds of simulated control intervals. A full human-assistance study may need a separately declared supervision horizon, shared by every comparator. A simulator paused during thinking must not make reasoning or human response free. Record actual delay and the delay-replay convention.

## 8. Novelty: concerns, candidates, and falsifiers

Mayank repeatedly asked whether the question was worthy and novel enough, whether the core should change, and how to protect the timeline. The honest position remains: the generic five-status framework is not enough to claim methodological novelty.

Established ingredients include failure prediction, frozen-policy wrappers, checkpoint branching, response-value prediction, expected utilities, selective reasoning, human escalation, teacher–student distillation, and calibration/abstention. More components do not automatically create a contribution.

Two related candidate emphases appear in the saved discussion:

1. **Outcome-based intervention reliability:** estimate benefit and downside, abstain when support is inadequate, and evaluate intervention-caused failure across an adaptive episode.
2. **Response selection under latency and feasible waiting:** choose assistance that remains useful after its delay and choose what the robot does while waiting.

Neither is an established novelty claim. Their exact relationship and final mechanism still need a focused decision and supervisor challenge. Delay/waiting can be an experimental factor even if it is not the final algorithmic contribution.

A proposed conditional outcome model was:

```text
q(h, r, delta, w, B)
  = P(completion | response r becomes usable after delay delta,
                   waiting behavior w, remaining budgets B)
```

The hypothesis is that state-dependent delay/waiting can change response usefulness or applicability, beyond a uniform time penalty. Delay need not monotonically reduce recoverability; opportunities can return. No such interaction has yet been demonstrated here.

### Closest-work leads recorded earlier

These are previously recorded research leads, **not a fresh literature review performed for this document**. Recheck primary papers and exact versions before citing them in the report. Prior notes distinguish full-method inspection from abstract/interface-level inspection.

| Work / source | Overlap or obligation recorded in the project |
| --- | --- |
| SAFE / VLA-FAIL — https://vla-safe.github.io/ ; https://arxiv.org/abs/2606.21386 | Lightweight VLA failure signals; failure prediction alone is a baseline/component |
| SafeLoop — https://arxiv.org/abs/2609.26313 | Frozen-policy forecasting/rollback; privileged training and wrappers are insufficient distinctions |
| RESCUE — https://arxiv.org/abs/2610.13516 | Counterfactual intervention values and budget-sensitive comparisons |
| ForkCast — https://arxiv.org/abs/2610.18650 | Candidate-view acquisition and selection; inspect acquisition-cost assumptions |
| CheckVLA — https://arxiv.org/abs/2607.26789 | Intervention/repair, latency and the scope of its stated guarantee |
| GUARD — https://arxiv.org/abs/2611.23886 | Harmful-correction control in a different setting; do not transfer guarantees without justification |
| RoC — https://arxiv.org/abs/2611.26341 | Related recovery/control lead requiring exact capability comparison |
| RoboIntervene — https://arxiv.org/abs/2612.05133 | Executed intervention usefulness and recovery-related supervision |
| ActiveMoMa — https://arxiv.org/abs/2612.03729 | Verified recovery distillation and retry/replan selection |
| CIR — https://arxiv.org/abs/2610.00372 | Intervention-learning precedent |
| Fast-ThinkAct — https://arxiv.org/abs/2601.09708 | Teacher–student planning; optional technique rather than novelty by itself |
| ThriftyDAgger — https://proceedings.mlr.press/v164/hoque22a.html | Risk/novelty-gated human assistance under budgets |
| VoLoAgent — https://github.com/NVlabs/VoLoAgent | Monitoring, VLM orchestration, recovery and human interface |
| Sentinel-VLA — https://proceedings.mlr.press/v306/li26fm.html | On-demand reasoning/recovery around status monitoring |

Classical active sensing, value of information, and resource-bounded planning also need comparison. B2FF was another lead to inspect. The original idea referenced ASPIRE; its mechanisms should be compared directly rather than treating a move from code policies to a VLA as automatically novel.

The standing request to keep looking for novelty-supporting or novelty-defeating evidence applies during research sessions. **No autonomous background search or reminder was established.**

### Required evidence and rejection rules

- Demonstrate useful distinct response needs on independent states before scaling labels.
- Use strong risk/uncertainty rules and a direct response-value learner with matched calibration/abstention.
- For a delay/wait hypothesis, compare simple delay-aware rules and a learner with latency inputs, not only a delay-blind baseline.
- Match information, response library, deadlines, samples, and resource accounting.
- Reject a stronger mechanism claim if simple matched controllers explain the gains or the opportunity test shows no useful interaction.
- Do not use a failure-prediction AUROC increase alone to support a controller/recovery claim.
- A careful negative experiment may be informative; it does not automatically guarantee a March journal paper.

## 9. Experimental design and paper evidence

The existing audited simulator harness is reusable groundwork. It supplies restored checkpoints, controlled continuations, requested/applied actions, state traces, timings, and videos. It is not already a labeled five-status dataset.

Keep all checkpoints and branches from a source episode in the same eventual split. Existing pilot cases are development data. Reserve task-disjoint evaluation for claims about monitor task transfer. Distinguish policy-sample variation from initial-state, task, and operator variation.

Baselines should include always-continue, fixed escalation rules, risk/uncertainty routing, slow diagnosis when flagged, and a direct response-value learner. Optional oracle choices are diagnostic upper bounds using privileged data, not deployable methods.

Report:

- Completion versus human request rate and human active time.
- Slow-call/compute burden, end-to-end latency and physical steps.
- Paired rescue and harm relative to continuation.
- Clean-task degradation and false alarms.
- Failure prediction, calibration and uncertainty when sample sizes support them.
- S2 information-use benefit, S3 correction usefulness, S4 diagnosis value and S5 actual operator outcomes.
- Episode/task-grouped uncertainty and invalid executions.

Fewer human requests without preserved completion is not a benefit claim. Avoid a large Cartesian collection before a staged opportunity pilot and throughput measurement. An earlier planning ceiling of 20,160 branches was not an authorized or completed collection, and does not automatically cover extra factors.

## 10. Checkpoint audits and restore diagnosis on the old machine

### First audit

Report: `/home/robotx/misc/runs/checkpoint_audit_20261211T145158_556464Z/report.json`.

Tasks 0, 4 and 7 had successful reference episodes of 105, 110 and 121 steps. Eighteen selected replays were compared.

| Restore variant | Matched |
| --- | --- |
| `legacy_plus_runtime` | 7/18 |
| `integration_plus_runtime` | 15/18 |

For integration-plus-runtime, the remaining mismatches were task 4 at steps 40 and 50 (qpos about 0.0461, qvel about 3.86), and task 7 at step 30 (qpos about 0.00326, qvel about 0.425). Some legacy errors were small numerical differences, while others were substantial trajectory differences. Script completion did not constitute a pass.

### Targeted restore diagnosis

Report: `/home/robotx/misc/runs/restore_diagnose_20261211T150444_252950Z/report.json`.

| Variant | Local replay and all-controls matches |
| --- | --- |
| `integration_forward` | 2/8 |
| `integration_no_forward` | 8/8 |
| `integration_forward_reapply` | 8/8 |

The prefix and uninterrupted controls passed in the shown cases. Forward without reapplication changed the warm-start field: reported warm-start errors included about 151 for task 0/step 40, 1.26 for task 4/step 40, 26 for task 4/step 50, and 78.9 for task 7/step 30. Removing forward or reapplying integration state afterward restored exact replay in the selected diagnostics.

The corrected procedure became **restore integration state → forward → reapply integration state**, plus the saved Python/runtime/RNG state. This is supported for the tested configurations; it is not a universal proof of snapshot completeness.

### Corrected audit

Report: `/home/robotx/misc/runs/checkpoint_audit_20261211T151247_911700Z/report.json`.

| Variant | Matched |
| --- | --- |
| `legacy_plus_runtime` | 14/17 |
| `integration_forward_reapply_plus_runtime` | 17/17 |

Selected checkpoints:

| Task | Checkpoints | Reference outcome |
| --- | --- | --- |
| 0 | 10, 30, 50, 70, 75 | Header partly absent from the pasted excerpt |
| 4 | 20, 45, 75, 130, 175, 185 | Failure at 220 steps |
| 7 | 15, 35, 45, 75, 110, 120 | Success at 127 steps |

Corrected replays reported qpos/qvel errors of zero throughout. Legacy failed task 7 at steps 15, 35 and 45; the first two showed qpos about 0.00328/0.00327 and qvel about 0.694/0.695.

### Fresh-process portability audit

Report: `/home/robotx/misc/runs/portability_audit_20261211T155915_042505Z/report.json`.

All **17/17** selected checkpoints matched in fresh processes, with qpos=0, qvel=0, success agreement and no error. This is same-host recorded-continuation evidence. It does not establish new policy-query determinism, portability to a different GPU/software stack, or current A100 equivalence.

## 11. Initial recovery pilot: what it actually revealed

Report: `/home/robotx/misc/runs/recovery_pilot_20261211T161127_798864Z/report.json`.

Five checkpoints × three policy repeats × three arms produced 45 branches. Arms were continue, short hold, and upward retract. The source notes record prefix and seeded-repeat controls; this was a development experiment with correlated states.

| Checkpoint | Continue successes | Hold successes | Retract successes |
| --- | --- | --- | --- |
| Task 0, step 30 | 3/3 | 3/3 | 3/3 |
| Task 4, step 45 | 0/3 | 1/3 | 1/3 |
| Task 4, step 75 | 2/3 | 0/3 | 0/3 |
| Task 4, step 130 | 0/3 | 0/3 | 0/3 |
| Task 7, step 35 | 3/3 | 3/3 | 2/3 |
| Total | 8/15 | 7/15 | 6/15 |

Relative to continuation:

| Intervention | Paired trials | Rescued | Harmed | Net success difference |
| --- | --- | --- | --- | --- |
| Hold | 15 | 1 | 2 | −0.0667 |
| Retract | 15 | 1 | 3 | −0.1333 |

The rescue was task 4/step 45/repeat 1. Hold and retract both rescued it. Both harmed task 4/step 75/repeats 1 and 2. Retract additionally harmed task 7/step 35/repeat 0. Retract rescued no additional trial beyond holding.

The pilot showed that intervention choice matters and can cause harm. It did not demonstrate an effective recovery method, a trained monitor, or statistical efficacy. Three repeats on five correlated checkpoints cannot support a broad success-probability claim. The right next work was definitions, applicability, calibrated control behavior, and independent states.

## 12. Goal/predicate inspection

Report: `/home/robotx/misc/runs/goal_inspection_20261212T122358_680558Z/report.json`.

The displayed goal was `on(akita_black_bowl_1, plate_1)`. Nine selected branches were inspected. Saved final labels and the installed geometric predicate agreed in all nine.

| Case | Continue | Hold | Retract |
| --- | --- | --- | --- |
| Task 4, checkpoint 45, repeat 1 | False | True | True |
| Task 4, checkpoint 75, repeat 1 | True | False | False |
| Task 7, checkpoint 35, repeat 0 | True | True | False |

Representative final XY center distances:

- Task 4/45: failed continuation about 0.401 m; hold 0.00419 m; retract 0.02307 m.
- Task 4/75: successful continuation 0.02014 m; failed hold 0.37707 m; failed retract 0.45670 m.
- Task 7/35: successful continue 0.01695 m and hold 0.01933 m; failed retract 0.03358 m.

This explains selected predicate outcomes, not a new stability or release guarantee. Preserve the official benchmark predicate.

## 13. Independent nominal collection

Early report: `/home/robotx/misc/runs/independent_trunks_20261212T124715_899929Z/report.json`.

| Task/init | Success | Steps | Checkpoints |
| --- | --- | --- | --- |
| 4/1 | True | 134 | 45, 75 |
| 4/2 | True | 115 | 45, 75 |
| 7/1 | True | 116 | 35, 75 |
| 7/2 | True | 123 | 35, 75 |

All 8/8 available recorded replays matched.

Expanded report: `/home/robotx/misc/runs/independent_trunks_20261212T161452_666901Z/report.json`.

| Init | Task 4 steps | Task 7 steps |
| --- | --- | --- |
| 3 | 128 | 120 |
| 4 | 128 | 122 |
| 5 | 136 | 115 |
| 6 | 153 | 153 |
| 7 | 133 | 113 |
| 8 | 127 | 127 |
| 9 | 122 | 119 |
| 10 | 121 | 127 |

All 16 episodes succeeded; 32/32 available replays matched. Together these were 20 successful nominal development episodes, not a failure dataset. The local notes distinguish copied reports/traces from untransferred remote artifacts; a message saying “copied” is not a checksum verification of every file.

An earlier historical clean smoke was recorded as Spatial 10/10, one episode per task. That is integration evidence rather than a robust benchmark success rate.

## 14. Motion calibration and controller discoveries

First blocker: `OffScreenRenderEnv` lacked `action_dim`; code that assumed it raised `AttributeError` at the OperationalSpaceController/action-dimension check.

Second blocker: `ValueError: Previous gripper command outside normalized range`. Requested policy outputs could slightly exceed nominal bounds; later diagnostic action examples include gripper −1.0062. Requested and actually applied actions, including existing environment transforms/clipping, must be distinguished. Do not silently change the policy action contract.

Completed report: `/home/robotx/misc/runs/motion_calibration_20261212T133356_338516Z/report.json`.

Twenty-four checkpoint/probe cells were evaluated with repeat agreement. The probes used zero delta, Z input 0.05, and Z input 0.10. Table values are reported displacement in millimetres.

| Task/init/step | Zero delta | Z 0.05 | Z 0.10 |
| --- | --- | --- | --- |
| 4/1/45 | 12.853 | 14.304 | 16.034* |
| 4/1/75 | 13.775 | 15.952* | 15.536* |
| 4/2/45 | 2.158 | 2.515 | 4.189 |
| 4/2/75 | 12.444 | 13.032 | 14.057 |
| 7/1/35 | 5.220 | 7.806 | 10.447 |
| 7/1/75 | 16.121* | 17.063* | 18.213* |
| 7/2/35 | 13.872 | 13.318 | 12.596 |
| 7/2/75 | 16.918* | 17.590* | 18.367* |

`*` means `post_step_displacement_limit`; other cells ended `probe_complete`.

Zero delta is not a stationary hold: observed movement ranged from 2.158 to 16.918 mm. A normalized Z input is not a calibrated physical displacement and need not produce a simple monotonic result in every state. A post-step cap is observed after a simulation step; the motion can exceed the threshold before stopping. Reproducibility does not establish response applicability or rescue benefit.

## 15. Fixed-anchor hold comparison

First blocker: `ValueError: Unrecognized installed orientation-update convention` from the installed-controller convention check. The implementation needed to follow the actual installed orientation semantics rather than an assumed convention.

Completed report: `/home/robotx/misc/runs/hold_comparison_20261212T143855_964579Z/report.json`.

| Task/init/step | Zero-delta displacement mm | Fixed-anchor displacement mm |
| --- | --- | --- |
| 4/1/45 | 12.853 | 3.782 |
| 4/1/75 | 13.775 | 13.072 |
| 4/2/45 | 2.158 | 1.791 |
| 4/2/75 | 12.444 | 8.643 |
| 7/1/35 | 5.220 | 5.510 |
| 7/1/75 | 16.121* | 14.050 |
| 7/2/35 | 13.872 | 8.566 |
| 7/2/75 | 16.918* | 16.141* |

All shown cells had repeat agreement. Sixteen cells were completed. Saved review notes report improved matched translation at 7/8 checkpoints and orientation at 5/8. Fixed anchor still moved substantially in some states and hit a displacement stop once. Short probes, at most about 0.25 s in the saved review, do not validate a general waiting behavior, long hold, or effective recovery.

## 16. Shared-machine scheduling and process checks

The user repeatedly checked availability with `nvidia-smi`, process listings, sockets, and service jobs. On the older RTX 5080 machine, large Python/Isaac/ECM27 evaluations often used around 12.5 GB of its 16 GB, with several renderer processes plus policy workers. Other screenshots showed roughly 1 GB desktop-only use or one active evaluation around 5 GB.

The detailed process list belonged largely to a separate ECM27 project under `/media/robotx/.../ecm27_pc`. Its monitor listened on port 8765; the intended FYP policy port was 18765. No listener on 18765 meant the FYP policy server was not listening at that observation; it did not establish that no GPU workload existed.

Do not kill unrelated workloads, change their services, or infer ownership solely from “python.” The user later clarified that a server had not actually been started at one point. Preserve the distinction between an occupied GPU, a missing FYP server, and a failed experiment. “No systemctl jobs” refers to pending service operations, not all running processes.

This access contention motivated coordinated university compute. The user was willing to inform the relevant person before using the cluster and later sought an uninterrupted allocation.

## 17. Gripper-dropout screen and policy-session mismatch

The planned controlled stress screen was four cases (tasks 4 and 7, initial states 3 and 4), three dropout durations (0, 5, 15 steps), and two repeats: 24 continuations.

The proposed fault triggers at the first requested gripper command above 0.5 and replaces only the applied gripper command with −1 for the specified window. Pose components remain unchanged; requested/applied actions and the fault schedule are logged. The old task deadline was 220 steps.

Validity gates include matching clean trajectories, prefault observation/key/action checks, and repeated-condition agreement. Historical tolerances were qpos/qvel at most 1e−8 for the stated clean state comparisons and action comparison atol 1e−7. Do not relax a tolerance simply to turn a mismatch into a pass.

### Failed attempts

1. `/home/robotx/misc/runs/gripper_dropout_20261212T173852_215195Z`: stopped with `Pre-fault policy action differs from nominal`.
2. `/home/robotx/misc/runs/gripper_dropout_20261213T074104_656418Z`: diagnostic isolated a step-zero mismatch before any physics action.
3. `/home/robotx/misc/runs/gripper_dropout_20261213T121634_274214Z`: another step-zero mismatch after a fresh reference; user confirmed the server had been restarted between reference and screen.

The detailed 07:41 diagnostic showed:

| Field | Value |
| --- | --- |
| Step / query step | 0 / 0 |
| Duration / repeat | 0 / 0 |
| Policy seed | 2273918128 |
| Maximum action difference | 0.0009763676757812423 |
| Per-component differences | 0.0008225103, 0.0008084111, 0.0004576724, 0.0001279447, 0.0000855630, 0, 0.0009763677 |
| Action comparison atol | 1e−7 |
| Current/reference dtype | float64 / float64 |
| Query matches source | True |
| Input digests | Identical in the diagnostic |
| Applied physics actions before mismatch | 0 |
| Two repeated live requests | Valid chunks, seed acknowledged, zero difference from first live chunk |

The later mismatch was about 0.000457672363. Repeated live requests were stable, but historical outputs differed. This does not prove that the input changed, nor establish the numerical mechanism behind cross-process drift. Do not attribute it definitively to CUDA, precision, or a particular library without evidence.

### Fresh reference and corrective protocol

Fresh reference: `/home/robotx/misc/runs/session_reference_20261213T082618_879689Z/collection/report.json`.

| Task/init | Outcome | Steps |
| --- | --- | --- |
| 4/3 | Success | 134 |
| 4/4 | Success | 127 |
| 7/3 | Success | 119 |
| 7/4 | Success | 123 |

All 8/8 available recorded replays matched. The instruction was to keep that policy process alive for the following screen. The user later confirmed it was restarted; therefore the next screen broke that same-process protocol.

The harness was extended to enforce reference lineage: process PID, start ticks, boot identity and reference-report hash, checked before simulator imports and around rollouts. `collect_session_reference.py --screen-after` chains fresh nominal reference collection and the screen only if required controls pass and the same server remains active. Stale references should fail before physics. Nominal failures are retained rather than replaced with convenient successful cases.

No valid gripper-dropout efficacy or recovery result was established. New-host provenance must be genuine; old absolute paths and historical commit constraints must not be rewritten just to satisfy validators.

## 18. Repository, copying, and authentication history

The user asked whether to keep the work in a repository. Agreed practice: version scripts, protocols, progress notes and compact reviewed evidence; preserve provenance; keep large weights/raw data and credentials out of ordinary Git.

Repository: **https://github.com/MShandilya707/MISC**. The user initially preferred SSH, then changed preference to **HTTPS** after `Permission denied (publickey)`. Making a repository public does not configure SSH authentication. During key setup, a PowerShell `Get-Content ... | Set-Clipboard` command was accidentally entered where ssh-keygen expected an output filename, causing a save failure.

Later HTTPS from the cluster failed first through proxy `172.16.31.200`, then with direct GitHub DNS resolution. A local Git bundle was transferred instead. A bundle containing `main` did not advertise a usable default HEAD, so clone fetched objects but left unborn `master` and could not check out.

Repair:

```bash
git -C "$HOME/misc/code" switch -c main --track origin/main
git -C "$HOME/misc/code" remote set-url origin https://github.com/MShandilya707/MISC.git
```

For a future initial bundle import, specify the branch:

```bash
git clone --branch main /path/to/misc-code.bundle "$HOME/misc/code"
```

A transfer of `raw_rgb.npz` once stopped at 24% with `Connection reset`; the user later said copying was done. Preserve/resume files and verify required artifacts rather than assuming every transfer succeeded. Several later messages also confirmed copying/completion without full manifests in chat.

Local project location:

```text
C:\Users\mayan\OneDrive\Pictures\Documents\ChatGPT\Experimental AAV Stuff\misc
```

Remote code location: `~/misc/code`. New setup scripts were also transferred individually to `~/misc/`, so a remote file can be newer than the remote repository checkout. Local commits and remote GitHub synchronization are different facts; do not assume a local commit was pushed. The last recorded local HEAD before this document was `0b109d4`; the earlier recorded GitHub state was older and was not freshly checked here.

## 19. Compute access, SSH, and supervisor communication

An earlier gateway command targeted `pytorch-ng-15142632`. DNS lookup for `proxy.nscc-gz.cn` failed; an IP-based connection reached the gateway but returned `target not found` during forwarding. That indicated a gateway/target resolution or allocation issue, not a working target SSH session.

`pytorch-ng-...` is the supplied target allocation/container hostname used behind the jump gateway. It is not the GPU model, password, or necessarily a publicly resolvable Internet hostname. Old allocation details can become stale.

The user could not easily contact the master's student supervising the work because WhatsApp/WeChat access differed between India and China. He wanted an email to the professor requesting current compute details and a scheduled slot, explaining that his personal GPU was insufficient for the intended work and that he wanted to use the winter break for simulations. He explicitly asked not to mention the 5080. The draft should sound polite, avoid blaming the master's student, and request help with access/coordination. **No email was sent by the assistant.**

Free/student online GPU resources were also discussed as alternatives, including notebook/credit-style options. No free allocation was established, and their limits/availability need fresh checking before relying on them for long rendering and policy jobs. The university A100 is now the active route.

The current server details came from a new message with a setup shell file named `pytorch-ng-1913444.sh` and a new jump-host command. That attached shell file was described as environment configuration; its exact contents are not reproduced here because the file itself was not supplied as readable source in this record.

## 20. New university allocation: reported inventory

User-provided inventory dated 19 December:

| Component | Reported value |
| --- | --- |
| Target alias | `pytorch-ng-1913444` |
| Shell hostname | `pytorch-ng-1913444-8w6fd` |
| Account | `hlkj_jfy_4` |
| Home | `/HOME/hlkj_jfy/hlkj_jfy_4` |
| OS | Ubuntu 24.04.1 LTS |
| GPU | NVIDIA A100-SXM4-80GB, one visible device |
| GPU memory | 81,920 MiB; initially unused |
| Driver | 595.91.07 |
| nvidia-smi CUDA capability | 13.2; this does not state which toolkit/runtime the Python env uses |
| MIG | Disabled |
| RAM | About 120 GiB, initially mostly free |
| Root overlay | 400 GB total, 266 GB used, 134 GB available |
| Shared `/app` mount | About 1.8 PB total, 515 TB globally available; not a personal quota statement |
| System Python | 3.12.3 at `/usr/bin/python3` |
| Existing tools | Git, uv, conda and tmux available |

The newest recorded successful gateway DNS result was `proxy.nscc-gz.cn → 121.46.19.23`, explicitly checked during the current sprint. Do not hardcode that IP forever; allocation/gateway details can change.

### Storage and persistence

The project setup creates an owned namespace under `HDD_POOL/mayank/misc` and uses `~/misc` as its alias. Earlier messages corrected a less suitable storage location to the account's HDD_POOL path. The resolved alias and backing-filesystem output have not yet been supplied for independent verification.

Ordinary SSH disconnection does not delete code, environments, weights or saved reports. Survival across stopping/deleting/recreating the allocation depends on the provider and backing storage. Do not promise that level of persistence without checking it.

```bash
readlink -f "$HOME/misc"
df -h "$HOME/misc"
```

Use the allocation-specific tmux socket/session:

```bash
tmux -L mayank-1913444 new-session -A -s misc
```

Detach with Ctrl+B, then D. tmux preserves processes across SSH disconnection while its host remains alive; it does not extend allocation lifetime or preserve a disconnected laptop-forwarding connection. No remote allocation was shut down by the assistant.

## 21. Working Internet route: laptop proxy plus reverse SSH forward

The cluster's configured proxy was unreachable, and direct GitHub access failed DNS. A loopback-only HTTP CONNECT proxy on the Windows laptop plus an SSH reverse forward provided a working download route. The user reported **PyPI HTTP 200** and subsequently successful policy installation/model loading.

This route must remain running for Internet downloads. It is scoped to the setup session; do not change shared shell startup files, system DNS or existing global environments. TLS certificate verification remains enabled.

### Terminal A — local Windows PowerShell

The prompt should start with something such as `PS C:\Users\mayan>`, not the remote `hlkj_jfy_4@...` Bash prompt.

For an already-created helper environment:

```powershell
$miscNet = Join-Path $env:TEMP "misc-net"
& "$miscNet\Scripts\python.exe" -m proxy --hostname 127.0.0.1 --port 18080
```

If that helper environment does not exist, its original creation commands were:

```powershell
$miscNet = Join-Path $env:TEMP "misc-net"
python -m venv "$miscNet"
& "$miscNet\Scripts\python.exe" -m pip install "proxy.py==2.4.10"
& "$miscNet\Scripts\python.exe" -m proxy --hostname 127.0.0.1 --port 18080
```

Leave the proxy running. Binding is to laptop loopback only.

### Terminal B — local Windows PowerShell, dedicated tunnel

Replace `<GATEWAY_USER>` with the current allocation's supplied gateway identifier; this file intentionally does not store it.

```powershell
ssh -N -T -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -R 127.0.0.1:18080:127.0.0.1:18080 -J <GATEWAY_USER>@121.46.19.23:8022 hlkj_jfy_4@pytorch-ng-1913444
```

Enter credentials interactively. A blank terminal after authentication is normal for this dedicated forwarding command. If a working reverse forward is already active, do not open a duplicate on the same remote port. Alternatively, one interactive SSH connection can carry the `-R` forward by omitting `-N -T`.

### Terminal C — remote Linux Bash

The installer sets these proxy variables itself. For a standalone connectivity check:

```bash
export http_proxy=http://127.0.0.1:18080
export https_proxy="$http_proxy"
export HTTP_PROXY="$http_proxy" HTTPS_PROXY="$http_proxy"
export all_proxy="$http_proxy" ALL_PROXY="$http_proxy"
export no_proxy="localhost,127.0.0.1,::1"
export NO_PROXY="$no_proxy"

curl --head --fail --silent --show-error \
  --connect-timeout 10 --max-time 30 \
  --output /dev/null --write-out 'PyPI HTTP %{http_code}\n' \
  https://pypi.org/simple/pip/
```

Git can have explicit proxy settings overriding environment variables; the setup scripts scope Git overrides too. One passing endpoint does not prove every source/weight host works.

## 22. New-host policy environment: completed stage

Prepared script: `setup_cluster_policy.sh`.

- OpenPI pinned to `215abfb217dbac7d5f1273282331b9b1866c0479`.
- LIBERO submodule pinned to `f78abd68ee283de9f9be3c8f7e2a9ad60246e95c`.
- Managed Python 3.11.16 for the policy environment.
- Policy environment at `~/misc/openpi/.venv`.
- Frozen upstream lock, JAX 0.5.3 with CUDA 12 dependencies.
- Scoped uv cache/interpreter directories under the project.
- Checks Git/PyPI connectivity, records source/software/storage information and a package freeze.
- Performs an actual GPU matrix computation and verifies its result.

User reported:

```text
JAX GPU COMPUTATION PASSED
POLICY ENVIRONMENT READY
```

This supports the setup stage, but the final remote manifest/freeze/log were not copied for independent inspection. System Python 3.12.3 is separate from the policy environment. The driver reporting CUDA 13.2 does not require using that runtime inside the environment. No global driver or conda changes were required.

The new OpenPI checkout has not been proven identical to the historical aav-sim source checkout; do not claim cross-host equivalence.

## 23. Model assets, checksum bug, and inference smoke test

Prepared script: `smoke_cluster_policy.py`.

Model assets: public `openpi-assets/checkpoints/pi05_libero` and `big_vision/paligemma_tokenizer.model`. Project cache: `~/misc/cache/openpi`. Default checkpoint directory: `~/misc/cache/openpi/openpi-assets/checkpoints/pi05_libero`.

The downloader uses anonymous gcsfs with explicit proxy-environment support. It checks source metadata, size, available published checksums, and local SHA-256 fingerprints; transfers to temporary files; publishes after verification; retains verified files between retries; checks metadata stability; and uses a file lock.

First failure: `/HOME/hlkj_jfy/hlkj_jfy_4/misc/runs/cluster_policy_smoke_20261219T164340_059294Z` stopped during inventory with `ValueError: Missing source checksum; inspect metadata before downloading` on a checkpoint OCDBT object. The initial helper incorrectly assumed every object had an MD5 checksum.

Correction: Google Cloud composite objects can expose CRC32C without MD5. Download-check version 2 accepts published MD5 and/or CRC32C, verifies every available checksum plus size, and still rejects malformed/missing integrity metadata. The existing lock already included google-crc32c 1.7.1. No cache wipe or environment reinstall was required.

Primary documentation recorded for that correction: https://cloud.google.com/storage/docs/composite-objects#composite_object_metadata . This was ordinary download-integrity verification, not a model change.

Local tests increased to **27 passing tests** after downloader regressions, covering CRC-only metadata, corrupt reuse, failed-transfer preservation and related checks. These tests do not substitute for remote execution.

The model smoke uses the existing seeded adapter, synthetic camera/state inputs and the same explicit policy key across three calls. It verifies finite action chunks, acknowledgement and equality for those calls; saves actions/timings/report. The user confirmed:

```text
PI05 MODEL INFERENCE PASSED
```

All three calls agreed. The actual final report, arrays and timings have not been independently inspected. This does not prove full-trajectory determinism, robot-task success, cross-process identity or cross-machine portability. No persistent policy server was established merely by running this finite test.

## 24. LIBERO installer: prepared, execution result pending

Prepared file: `setup_cluster_libero.sh`.

It verifies pinned OpenPI/LIBERO sources; creates a separate managed **Python 3.8.20** environment at `~/misc/openpi/examples/libero/.venv`; resolves the upstream simulator/client requirements; checks package consistency; and saves a timestamped freeze/log.

Core intended simulator versions include MuJoCo 3.2.3, robosuite 1.4.1 and NumPy 1.22.4 with the upstream Python-3.8-compatible stack. The `np.MachAr` deprecation warning and missing-private-macros robosuite warnings occurred repeatedly in earlier runs; they were not the traceback causes described above.

Default environment:

```bash
export LIBERO_CONFIG_PATH="$HOME/misc/libero-config"
export MUJOCO_GL=egl
export PYOPENGL_PLATFORM=egl
export MPLBACKEND=Agg
export PYNPUT_BACKEND=dummy
```

The script writes the owned LIBERO path configuration before import to avoid interactive setup. It rejects an existing mismatched configuration rather than silently overwriting it.

Its test creates Spatial task 0/init 0, seeds/settles the scene, checks controller/frequency/finite state, and verifies two nonuniform uint8 RGB arrays of shape 256×256×3: `agentview_image` and `robot0_eye_in_hand_image`. It saves raw arrays, display PNGs and a report, with graphics backend/library/vendor/renderer details where available.

Expected output:

```text
LIBERO RENDER TEST PASSED
SIMULATOR ENVIRONMENT READY. Policy-client integration and replay checks remain next.
```

Logs: `~/misc/logs/cluster_libero_setup_TIMESTAMP.log`. Results: `~/misc/runs/cluster_render_check_TIMESTAMP/`.

EGL availability is not implied by successful JAX computation. Explicit `osmesa` is an alternative recorded configuration if its libraries are present, not an automatic hidden fallback. Inspect actual errors before changing graphics dependencies; no system-driver replacement was authorized or needed by the prepared workflow.

Embedded Python syntax was checked locally. Bash could not run inside the assistant's Windows sandbox because of an MSYS permission failure, so the remote command first uses Linux `bash -n`.

## 25. Exact next step after the shell mix-up

The latest user pasted the following into remote Bash:

```powershell
$miscNet = Join-Path $env:TEMP "misc-net"
& "$miscNet\Scripts\python.exe" -m proxy --hostname 127.0.0.1 --port 18080
```

Bash rejected it. The fix is to run those lines in **local Windows PowerShell**, leave the proxy running, establish one working reverse tunnel from a local Windows tab, then return to the remote shell.

If the installer has not already been copied, transfer it from Windows using current connection details:

```powershell
scp -J <GATEWAY_USER>@121.46.19.23:8022 "C:\Users\mayan\OneDrive\Pictures\Documents\ChatGPT\Experimental AAV Stuff\misc\setup_cluster_libero.sh" hlkj_jfy_4@pytorch-ng-1913444:/HOME/hlkj_jfy/hlkj_jfy_4/misc/setup_cluster_libero.sh
```

In **remote Linux Bash**, inside the project tmux session:

```bash
if bash -n "$HOME/misc/setup_cluster_libero.sh"; then
    bash "$HOME/misc/setup_cluster_libero.sh"
fi
```

Capture the first error or the final success lines. At this record's cutoff, neither transfer nor a passing render result has been confirmed. Do not record simulator readiness until the real output arrives.

After rendering passes:

1. Inspect both saved images and retain the render report/freeze.
2. Verify the real policy-client connection and observation/action transformations.
3. Establish new-host provenance and clean/repeat controls using the same live policy process.
4. Only then resume the controlled stress/opportunity pilot.
5. Use those outcomes to choose useful responses and the first monitor/data design.

Old aav-sim commands are historical references, not copy-paste-ready commands for the A100. They contain old paths, source identities and reference-lineage assumptions. Preserve original reports and tolerances while building genuine new-host records.

## 26. Nightly stopping and saving progress

The user twice clarified that he wanted to sleep, not begin another setup step. The handoff was saved rather than treating that as permission to continue running new jobs.

Saved files, installed environments, downloaded weights and completed reports remain on disk after an ordinary disconnect. Foreground shells/processes may not survive without tmux; laptop proxy and forwarding processes are temporary. Reconnect, attach tmux, and restart those helpers before downloading again.

Do not delete the allocation or assume a provider stop/recreate preserves container-local storage. Verify backing storage. No assistant action stopped remote work or extended the allocation.

## 27. Interim report and professor brief

Working report title: **Failure Prediction and Intervention Selection for Frozen Vision-Language-Action Policies**.

Proposed structure:

1. Introduction, motivation and bounded objectives.
2. Background and closest-work comparison.
3. Failure, recoverability, observations, budgets and five operating responses.
4. Proposed monitor/selection method and response contracts.
5. Experimental setup, source/model provenance, splits, baselines and validity controls.
6. Preliminary results: replay, pilot rescue/harm, predicates, nominal controls, motion and hold behavior.
7. Limitations, novelty uncertainty, access constraints and remaining work.

The writing can proceed without a positive recovery result. Mark proposals as proposals; do not insert placeholder predictor accuracies or claim a validated five-status system. The university template, page limit and final interim submission date still require confirmation. Earlier planning reserved about 5–7 hours/week for writing within the 20–30-hour total, not on top of it.

The professor brief should include the current question, closest overlap, exact candidate distinction/falsifier, response definitions, existing evidence, December work and revised January–March milestones. Compute delays and missing gates should be visible rather than concealed.

## 28. Resume request

The user asked to put the FYP on his resume. Appropriate framing is ongoing research/development on frozen-VLA failure monitoring and recovery/assistance selection, with truthful infrastructure accomplishments such as reproducible checkpoint replay and controlled intervention evaluation.

Do not state that a learned predictor is trained, the method improves success, a five-status system is validated, or a paper is published. The 17/17 result must be described as selected replay validation, not task success or a recovery improvement. No final resume file was created in this chat record.

## 29. Project files worth retaining

All paths below are relative to the local `misc` repository unless noted.

| File/group | Purpose |
| --- | --- |
| `../Mayank-Idea.md` | Original wider project idea |
| `../runtime_recoverability_aware_handoff_for_frozen_vlas.md` | Related conceptual handoff source |
| `operating_statuses_2026-12-12.md` | Accepted five-status distinctions |
| `failure_and_response_contracts_2026-12-12.md` | Definitions, numerical targets and response contracts |
| `experimental_specification_2026-12-12.md` | Experimental design |
| `paper_roadmap_2026-12-12.md` | Research gates and original schedule |
| `supervisor_december_brief_2026-12-14.md` | Brief draft; sending not confirmed |
| `interim_report_outline.md` | Writing structure and preparation checklist |
| `novelty_assessment_2026-12-12.md`, `novelty_watch.md` | Overlap, candidate claims and falsifiers |
| `pilot_video_review_2026-12-12.md`, `goal_inspection_review_2026-12-12.md` | Reviewed development evidence |
| `motion_calibration_review_2026-12-12.md`, `hold_comparison_review_2026-12-12.md` | Short-controller-probe interpretation |
| `failure_opportunity_screen_2026-12-12.md`, `controlled_stress_pilot_protocol.md` | Opportunity/stress-screen planning |
| `checkpoint_audit.py`, `checkpoint_audit_v2.py` | Historical replay audits |
| `checkpoint_restore_diagnose.py`, `checkpoint_portability_audit.py` | Restore diagnosis and fresh-process controls |
| `recovery_pilot.py`, `inspect_pilot_goals.py` | Branch pilot and goal inspection |
| `collect_independent_trunks.py` | Nominal development collection |
| `calibrate_checkpoint_motion.py`, `compare_checkpoint_hold.py` | Motion/wait calibration |
| `serve_seeded_policy.py` | Seeded policy adapter/server |
| `collect_session_reference.py`, `screen_gripper_dropout.py` | Same-process references and controlled screen |
| `setup_cluster_policy.sh`, `smoke_cluster_policy.py` | New-host environment and inference checks |
| `setup_cluster_libero.sh` | Pending simulator installation/render check |
| `cluster_network_setup.md` | Scoped laptop-proxy route and bundle repair |
| `next_session_handoff.md` | Immediate execution handoff; newest section supersedes old-host commands |
| `progress/`, `results/`, `tests/` | Dated progress, reviewed evidence and local verification |

Some dated documents retain earlier pending wording followed by later updates. Read their chronological updates and the current evidence ledger together. This consolidated record preserves the cutoff rather than retroactively marking unrun stages as complete.

## 30. Outstanding decisions and unresolved questions

- Which precise contribution survives the strongest related-work comparison?
- Is the primary mechanism intervention-harm reliability, latency/wait-conditioned response selection, or a narrower demonstrable combination?
- Which physical corrections have reproducible benefit and observable applicability?
- Can a real evidence-acquisition protocol help beyond matched delay/motion?
- What does deliberate diagnosis add over direct response values and simple rules?
- What operator protocol and delay are realistic, and when is human data available?
- Which compact monitor/features are sufficient after useful labels exist?
- Can the whole controller improve completion/assistance trade-offs on held-out episodes/tasks without harming clean behavior?
- What are new-host simulation/branch throughput, end-to-end latency and storage requirements?
- What caused historical cross-process policy drift, and which reproducibility scope is actually needed?
- Does the current allocation provide usable EGL, and what filesystem persists beyond its lifetime?
- What dates and report scope remain feasible after the compute delay?

The immediate executable gate is still **LIBERO installation and two-camera rendering on the A100**, followed by policy integration and fresh controls. The strongest current research assets are the audited harness and concrete negative/diagnostic findings, not a completed learned method or proven novelty.

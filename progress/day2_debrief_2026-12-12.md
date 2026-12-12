# Day 2 debrief - 12 December 2026

Timezone: Asia/Singapore. This closes the second working session. Policy inference, the initial clean-task smoke test and the original restore/fresh-process audits were already available coming into this session; they are not counted as new results today.

## Overall assessment

Today strengthened the experiment platform and exposed assumptions that would have made later recovery comparisons misleading. We can reproduce selected continuations, audit what the benchmark calls success, and measure what an intervention actually does. The next priority is failure/recovery opportunity data and a defensible contribution decision.

No failure predictor has been trained. No local recovery strategy, evidence-acquisition protocol, slow diagnosis route or human takeover has demonstrated reliable benefit. The five statuses remain the agreed scope. Methodological novelty remains unresolved, and March submission is a planning target rather than a result we can guarantee from current evidence.

## Completed today

- [x] Audited the installed goal predicate against saved branches. The bowl-on-plate predicate requires object contact, centre-height ordering and horizontal centre distance below 30 mm. One apparent placement failure was at 33.581 mm, with contact present. Official success does not explicitly require release or stable dwell. This improved mechanism interpretation without changing the benchmark.
- [x] Collected four fresh nominal development episodes on tasks 4 and 7, initial-state IDs 1 and 2. All four succeeded; all eight available checkpoint replay controls matched. These are clean controls, not a robust 100% success estimate or rescue opportunities.
- [x] Completed 24 short motion-calibration cells, each repeated twice. Zero pose delta allowed 2.2-16.9 mm movement on the selected states. Source inspection showed that position targets are updated from current position, while zero orientation delta can retain an earlier target. A null input is not a fixed-pose hold.
- [x] Implemented and tested a bounded fixed-anchor candidate. Six local regression tests pass, including float32 behavior. The simulator completed 16 comparison cells, each repeated twice; all saved numeric arrays reproduce exactly. Independent checks covered 32 traces, 64 videos and eight nominal replay controls.
- [x] Compared hold modes at equal elapsed offsets. Translation drift improved at seven of eight checkpoints; orientation drift improved at five. Fixed anchor still reached the displacement stop once, and contact/object behavior varied. It remains an experimental candidate, frozen for now rather than opened to another tuning sweep.
- [x] Established the public MISC repository and HTTPS workflow, ignore rules, LF source handling, pinned helper hashes, reviewed manifests and progress records. Verified remote main at commit 5ccce2e before this debrief. Raw datasets, weights, videos and run folders remain outside Git and need separate backup.
- [x] Updated the 14 December supervisor brief with verified evidence, all five responses, staged December deliverables, the intervention-reliability emphasis, closest-work overlaps and explicit rejection tests. No message has been sent to the professor.
- [x] Prepared the exact bounded 16-episode nominal failure-screen protocol and commands. It has not run because the shared GPU is occupied.

The two controller studies comprise 80 short probe executions; they are controller-characterization runs, not 80 recovery trials.

## Most useful lessons

1. Timing and phase matter. The same task and checkpoint step can have different grasp/contact states across initial conditions. Fixed step numbers are sampling locations, not valid intervention triggers.
2. Smaller robot drift does not establish better task outcome. One fixed-anchor branch retained some contact while moving the bowl slightly more; other branches changed whether contact occurred at all. Contact records do not certify a secure grasp.
3. Runtime features and offline labels must remain separate. True poses, contacts and goal predicates are useful for auditing, but cannot silently become a deployable monitor or verifier.
4. Counterfactual outcome labels, multiple responses, selective reasoning, distillation and a harm threshold already have close precedents. Our next central mechanism must survive a comparison with a calibrated direct response-value learner using the same information, data, actions and budgets.

## Engineering mistakes and correction

Three avoidable assumptions caused reruns: accessing an absent outer-wrapper action_dim, rejecting inherited gripper values that the nominal policy had already used, and using a float64-level tolerance for a helper with float32 quaternion conversion. These were assistant implementation errors. They were corrected with wrapper/source-data regressions and tests against official version-specific function bodies. Failed runs remain diagnostic records, not manipulation failures. The lesson is to test against actual installed interfaces and recorded inputs before asking for another remote run.

## Outstanding work

- [ ] Obtain failure opportunities with an explicit endpoint and reliable source states.
- [ ] Validate at least one useful failure-specific correction, then test a second distinct candidate with rescue and clean-task harm controls.
- [ ] Demonstrate information-specific benefit for S2 and net value for S4 over matched simpler selectors.
- [ ] Implement and measure the S5 operator path; a request is not a successful rescue.
- [ ] Freeze episode/task splits, collect suitable outcome data, and train/calibrate the monitor.
- [ ] Resolve the central methodological claim and its falsifier before scaling data generation.
- [ ] Coordinate university GPU access and preflight its environment; verify the clean UR5 policy and interfaces after mid-January access.

## Tomorrow's priorities - 13 December

1. Arrange a usable compute slot. The last check showed 12,552/16,303 MiB GPU allocation and no policy listener. Do not load pi05 into the remaining approximately 3.7 GiB or stop unrelated jobs. Coordinate the two A800 allocation before relying on it.
2. Run the fixed 16-episode development screen: tasks 4 and 7, initial-state IDs 3-10, existing seed schedule and 220-step deadline, retaining every outcome and up to 32 checkpoints. Review natural failures and clean controls. If all succeed, stop adding nominal seeds and specify a separate controlled-stress protocol before execution.
3. Use the observed failure mechanisms to define one correction's runtime applicability, action, cost and verifier; test a small paired opportunity set before expanding or training.
4. Finish the contribution/comparison decision and review the professor brief. By 14 December the supervisor should receive a concrete plan, known overlap, proposed distinction, cost and falsifier. An unsupported novelty claim must not be hidden by more architecture or more data.

The first full simulation manuscript draft remains targeted for 10 January, conditional on the December contribution and evidence gates. The next major progress marker is useful failure/recovery evidence and a distinct claim, rather than additional controller plumbing.

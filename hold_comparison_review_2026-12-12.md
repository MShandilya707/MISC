# Hold comparison review - 12 December 2026

Run: `hold_comparison_20261212T143855_964579Z`. Execution commit: `8b665df8a35f5b203f90833d9eb4afef4fa29011`, recorded clean on aav-pc-cad. The code and shared-driver hashes match both local files and the recorded Git tree. Source collection report hash matches. Detailed reviewed numbers are in `results/hold_comparison_2026-12-12.json`.

## Verification

All 32 numeric traces are finite and aligned with 32 offline audit logs. Independent comparison of every numeric array between repetitions gives maximum absolute difference exactly zero. All 64 MP4 files decode with the expected step count plus one; all 128 before/after PNG files decode. All eight saved nominal replay controls pass. Installed orientation preflight diagnostics identify the left-update convention within the recorded float32 tolerance and reject the right-update model.

Visual review covered both modes' final external and wrist images for drawer / initial state 1 / step 75 and stove / initial state 2 / steps 35 and 75: 12 selected PNGs. Decoding all images/videos is not equivalent to visually annotating all of them.

## Equal-duration comparison

Compare each pair over the minimum of its two executed durations. The following values are maximum EEF displacement from its initial position over that shared prefix, not unequal-duration endpoint subtraction.

| Task / initial state / checkpoint | Matched steps | Zero delta (mm) | Fixed anchor (mm) |
| --- | --- | --- | --- |
| Drawer / 1 / 45 | 5 | 12.853 | 3.782 |
| Drawer / 1 / 75 | 5 | 13.775 | 13.072 |
| Drawer / 2 / 45 | 5 | 2.158 | 1.791 |
| Drawer / 2 / 75 | 5 | 12.444 | 8.643 |
| Stove / 1 / 35 | 5 | 5.220 | 5.510 |
| Stove / 1 / 75 | 4 | 16.121 | 13.060 |
| Stove / 2 / 35 | 5 | 13.872 | 8.566 |
| Stove / 2 / 75 | 3 | 16.918 | 14.708 |

Fixed anchor reduces maximum translation in seven of eight shared prefixes. It reduces maximum orientation change in five of eight; orientation drift is worse in the other three stove checkpoints (1/75, 2/35, 2/75). Translation improvement therefore does not establish an overall pose or manipulation benefit. These are correlated development checkpoints from four source episodes, not eight independent task trials.

Across the complete executed traces, fixed anchor reaches the 15 mm post-step stop once, versus twice for zero delta. It uses the translation input norm cap on three checkpoints. Its final one-interval finite-difference EEF speeds remain approximately 0.008-0.038 m/s. That is not settled stationary behavior. Fixed anchor on stove / 2 / 75 runs for four steps and stops at 16.141 mm, so its extra executed step must not enter the shared three-step comparison above.

## Object and contact evidence

At drawer / 1 / 75, zero delta changes gripper-bowl contact-record counts from 8 to 0; fixed anchor changes them from 8 to 3. The bowl moves about 8.922 and 9.548 mm respectively over five steps. Retaining some contact is not a secure-grasp certificate, and smaller EEF drift did not give smaller bowl displacement here.

At stove / 2 / 35, zero delta moves into bowl contact (0 to 2 records) while fixed anchor remains at zero contact. The bowl moves about 0.448 mm under zero delta and is unchanged at logged precision under fixed anchor. These are different interaction states, not interchangeable pause implementations. Neither branch is a demonstrated recovery.

At the carrying-phase stove checkpoints, gripper-bowl contacts remain present over the recorded window, but the bowl still moves about 11.208-12.837 mm under fixed anchor at the matched offsets. Contact entries alone do not establish load bearing, slip absence or longer-duration grasp retention. Simulator contacts and object poses are offline diagnostics and cannot become a privileged runtime applicability gate.

## Decision

Freeze this implementation as **fixed_anchor_v1, experimental**. Keep zero_delta as its explicitly defined baseline. Do not call either a universally validated stop, an information-acquisition action, or an extended human-handoff wait. No runtime admission threshold can be calibrated from eight selected states. A future response may use this candidate only with its declared experimental scope and explicit failure/abstention behavior.

Do not run another hold gain/cap sweep now. The useful finding is that intervention mechanics depend on the pre-intervention state, and reduced robot drift alone does not establish preserved task opportunity. This is experimental groundwork, not methodological novelty or efficacy evidence.

Return to the core failure/recovery question with one bounded nominal failure-opportunity screen. Use the unchanged collector on development tasks 4 and 7, fresh initial-state IDs 3-10 inclusive, fixed simulator seed 7, the existing per-request policy seed scheme and 220-step deadline. Collect all 16 planned episodes without selecting favorable outcomes. Save the same cameras, proprioception, goals, contacts and up to 32 fixed checkpoints; early success may reduce checkpoint coverage. Retain full episodes when planning any eventual train/validation split.

This screen asks whether natural continuation failures and usable pre-failure states occur often enough for response experiments. It is not a monitor training dataset or held-out evaluation. If it supplies no failures, stop extending nominal seeds and define a separate controlled-stress protocol before execution. Do not cherry-pick seeds or label all early states in a failed episode as already failed. Larger monitor training, intervention branching and novelty claims remain gated on useful response opportunities and the outstanding contribution comparison.

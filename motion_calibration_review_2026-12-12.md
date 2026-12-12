# Motion calibration review - 12 December 2026

Source run: `motion_calibration_20261212T133356_338516Z`, motion_calibration_version=2. Reviewed the files copied from aav-sim into the local project. This review concerns deterministic controller characterization on eight selected nominal development checkpoints, not rescue efficacy, generalization or a novel method.

## Artifact verification

The report is complete and contains 24 cells: eight checkpoints times three input choices, each repeated twice. The script SHA256 and independent collection report SHA256 match the local source files. All 48 numeric traces are finite, have the expected state/action/proprio lengths and retain the recorded gripper command. All 48 offline log streams have aligned step indices. All 96 MP4 files decode to steps+1 frames, all 192 before/after PNGs decode, and all eight saved nominal replay controls report a match. Independent comparison of every saved numeric array between repetitions gives maximum absolute error exactly zero.

Recomputed the matched-elapsed-offset displacement differences for all 24 cells; they agree with the reports. Decode/integrity checks are not a claim that every video or image has been visually examined. Visually checked both before/after camera views for the largest zero-delta stove case (task 7, initial state 2, checkpoint 75), alongside earlier nominal checkpoint views. No new grasp or contact-mechanism label is assigned from this limited visual sample.

Nine cells reach the post-step displacement stop, including two zero-delta cells. The maximum zero-delta displacement spans 2.158-16.918 mm; maximum displacement over all probes is 18.367 mm. A post-step stop can overshoot its 15 mm threshold and does not guarantee a physical envelope. Truncated probes must not be interpreted as equal-duration executions unless their actual offsets agree.

## What the motion vectors show

At matched elapsed offsets, positive Z input adds upward EEF displacement relative to zero delta at every checkpoint. Differences below are in the recorded EEF position coordinates; they are physical response differences, not the controller's nominal setpoint or a guaranteed commanded travel distance.

| Task / initial state / checkpoint | Compared offset: input 0.05 / input 0.10 | Added Z for input 0.05 (mm) | Added Z for input 0.10 (mm) |
| --- | --- | --- | --- |
| Drawer / 1 / 45 | 5 / 5 | 2.574 | 5.133 |
| Drawer / 1 / 75 | 5 / 4 | 2.712 | 4.236 |
| Drawer / 2 / 45 | 5 / 5 | 1.220 | 3.218 |
| Drawer / 2 / 75 | 5 / 5 | 2.513 | 5.021 |
| Stove / 1 / 35 | 5 / 5 | 2.563 | 5.226 |
| Stove / 1 / 75 | 4 / 4 | 2.173 | 4.345 |
| Stove / 2 / 35 | 5 / 5 | 2.303 | 4.979 |
| Stove / 2 / 75 | 3 / 3 | 1.549 | 3.098 |

Each entry is compared with its zero-delta trace at the same offset. Do not compare 0.05 versus 0.10 at unequal offsets as a response-gain estimate. Added lateral motion reaches about 1.515 mm on this set, so even this short Z-input probe is not a perfectly isolated translation.

The apparently decreasing displacement norm at stove / 2 / 35 has a straightforward vector explanation. Zero delta ends about 8.304 mm below the initial EEF height; input 0.10 ends about 3.325 mm below it. The input adds about 4.979 mm upward relative to the baseline while the whole motion still ends below its starting height. A smaller total norm does not mean the Z response reverses.

## Installed controller semantics

The saved controller source is byte-identical across the four episode folders. Configurations use fixed-impedance, delta-pose OSC with normalized six-axis pose inputs. Translation scaling maps [-1,1] to [-0.05,0.05] metres of target offset per policy update. Thus Z inputs 0.05 and 0.10 specify nominal offsets 2.5 and 5 mm from the current controller position at each update; actual achieved motion is measured separately.

The source's `set_goal` updates the positional target from `self.ee_pos` and the current scaled delta at each policy update. Repeating zero delta therefore does not retain the checkpoint's position as a persistent anchor. The source also updates `goal_ori` only when an orientation delta is nonzero or an explicit orientation target is supplied; zero orientation input can retain an earlier policy orientation target. A null pose input is consequently not an instantaneous stop or a fixed pose hold.

Offline inspection of the saved controller runtime fields supports relevant initial transients: cached EEF speeds span approximately 0.010-0.271 m/s, and cached orientation target errors span about 0.26-4.63 degrees at these checkpoints. These are controller-cache values, not an independently synchronized sensor measurement. Continuing momentum, retained targets and contact dynamics are plausible contributors to motion, but this audit does not causally apportion them.

## Consequences and next step

Keep the earlier hold branches labelled as their actual zero-pose-delta protocol; do not retrospectively rename them stationary holds or evidence acquisition. Their recorded rescue/harm outcomes remain outcomes of that protocol.

Define a separate, versioned fixed-anchor wait candidate before more recovery trials. It must retain a declared checkpoint position/orientation target, use the same permitted observations and controller limits, preserve explicit gripper behavior, and log target error, velocity, overshoot, saturation, contact/grasp changes offline and actual duration. Fixed-anchor control also cannot promise zero transient displacement. First compare it with zero delta on the same checkpoints and abstain where its allowed motion or grasp preservation cannot be supported.

No successful fixed-anchor hold, runtime grasp detector, withdrawal/retry strategy, calibrated failure predictor, five-status ground truth, or intervention reliability guarantee is established by this calibration. The completed work resolves controller semantics and provides reproducible measurements needed to implement those responses honestly.

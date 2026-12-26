# Related work (draft, 26 Dec 2026)

## Failure detection from a policy's internals and outputs

SAFE (Gu et al.) trains a small MLP or LSTM on the last-layer features of a vision-language-action (VLA) model, using one success or failure label per rollout, and sets a time-varying threshold by conformal prediction. It is tested on tasks held out from training. FailureSpot (Ma et al.) targets when a failure starts: it pretrains on weak labels derived from action chunks, then asks for timestamp labels on the most uncertain rollouts. TRACE (Shen et al.) reads how action-to-action attention changes between planning steps. ReAP (Liu et al.) combines failure recognition from frozen visual features with a prediction of the risk of the next action chunk.

Other monitors need no failure data. VLA-FAIL (Seligmann et al.) raises an alarm on either a feature distance from the fine-tuning data or disagreement between overlapping action chunks. The consistency idea follows STAC, part of Sentinel (Agia et al.).

## Monitors that use vision-language models

Sentinel runs STAC for erratic behaviour beside a vision-language model that judges task progress from video, and stops when either raises an alarm. Its authors note that this union can increase false alarms and leave better combinations to future work. Guardian (Pacaud et al.) fine-tunes a vision-language model to verify plans and subtask execution. RoboMonitor (Ajith et al.) trains a monitor, initialised from a vision-language model, to report task phase, failure and completion.

## What this work examines

In simulation, a run that fails usually lasts until the time limit, so elapsed time alone can reveal failure. SAFE and VLA-FAIL both design their evaluation to avoid rewarding this. We instead treat the timeout as the detector to beat: at the same budget of interrupted successful runs, we measure how much earlier a learned monitor raises an alarm and how many failures it misses. We test three kinds of generalisation separately: new starting positions, new tasks and new fault types.

<!-- Add the agent comparison here only once it has results. -->

## Notes before submission (delete from the paper)

**What is and is not new**
- Running a signal-based detector beside a vision-language model is **not** new: Sentinel does it.
- Unseen-task testing is **not** new: SAFE, FailureSpot and others do it.
- In the text read, we found no paper that compares against a timeout as a detector, or that holds out whole fault types. Check this again before claiming it.
- A possible agent contribution: call the model only when the cheap detector is unsure, inside one shared false-alarm budget, and report the cost in calls and seconds. Untested.

**Gaps a reviewer is likely to raise**
- SAFE is the obvious baseline and we do not have it. It needs features from inside the policy.
- One policy (pi0.5), one suite (LIBERO-Spatial), injected faults, simulation only.
- Our threshold comes from training runs. It carries no conformal guarantee; do not imply one.

**How well each paper was read** (by a reading assistant; verify every sentence above against the PDF)
- Sentinel: main text; appendices not read. arXiv 2410.04640
- SAFE: main text and tables, parts summarised. arXiv 2506.09937. The project page says NeurIPS 2025; check the citation.
- VLA-FAIL: parts summarised, one table unreadable. arXiv 2606.21386
- FailureSpot: about the first half verbatim, rest summarised. arXiv 2609.04277
- TRACE 2612.06941, RoboMonitor 2609.30715, ReAP 2610.16309, Guardian 2512.01946: partly summarised.
- STAC is cited through Sentinel. Robometer and FAIL-Detect appear as baselines in these papers and are not read.

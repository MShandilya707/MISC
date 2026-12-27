# Draft: method and results

First draft, 27 December 2026. Rewrite in your own words and check each figure before use. `[TODO]` marks
what is missing. All experiments are in simulation.

## 1. Problem

A frozen vision-language-action policy attempts a manipulation task. A run fails if the task is not completed
within 330 control steps. While the run is in progress, a detector may raise one alarm predicting failure,
using only information available at that moment. A useful detector alarms early, on most failing runs, while
alarming on few successful ones.

## 2. Method

### 2.1 Setup

We use the pi0.5 policy with its released LIBERO checkpoint [TODO cite] on the ten LIBERO-Spatial tasks
[TODO cite], without further training. The policy plans an action sequence and we execute five actions before
asking again (20 control steps per second in simulation). Each run starts from a benchmark initial state after
ten settling steps.

### 2.2 Injected failures

The unchanged policy rarely fails on these tasks, so we disturb runs in three ways:

- **Object shift:** the object to be picked moves 6 cm horizontally when the gripper is first commanded to close.
- **Forced drop:** the gripper is held open for 80 steps, beginning 20 steps after the first close command.
- **Goal shift:** the target location moves 15 cm, 40 steps after the first close command.

The detector is never told which disturbance, if any, was applied, or when.

### 2.3 Data

The development set has 1,000 runs: 10 tasks x 25 initial states x 4 conditions (undisturbed and the three
disturbances). 212 runs fail (undisturbed 3, object shift 70, forced drop 53, goal shift 86). In 24 goal-shift
runs the run ended before the disturbance applied. The final test has 320 further runs on 8 initial states used
for neither training nor design choices.

### 2.4 Detector

At every policy query from step 30, a logistic regression (L2 penalty 10, standardised inputs) estimates the
probability that the run will fail. Its inputs are:

- elapsed time (and its square) and the task identity;
- end-effector position and orientation, gripper joint positions and opening width;
- the change in position and width over the last 10 and 20 steps;
- the mean and spread of the last 10 actions and the mean of the last 30;
- the smallest and largest width over the last 30 steps.

Each training check is labelled with the outcome of its run. An alarm is raised when the estimate stays above a
threshold for three consecutive checks. The threshold is the lowest one that would interrupt at most 5% of
successful training runs, computed from predictions of models that did not see the run's initial state.

**Combined variant.** We add the policy's internal action features (last-layer outputs at the first and last
denoising step, for the first and last planned action), reduced to 128 principal components fitted on training
runs. The policy's actions are unchanged; the features are computed in a second pass.

### 2.5 Baselines

- **Time limit:** alarm after a fixed number of steps, set by the same 5% rule.
- **SAFE-style** [TODO cite SAFE]: an MLP and an LSTM on the policy features. Our version differs from the
  published one: the threshold follows our 5% rule instead of conformal prediction, and settings are chosen on
  training initial states.
- **Other inputs and models:** image features from the policy's encoder, and a small GRU.

### 2.6 Evaluation

We report failures detected, successful runs interrupted, and the step of the alarm. On the development set we
test three kinds of new data: initial states, disturbance types and tasks not seen in training. The final test
fixed the two detectors and the measures before any of its runs.

## 3. Results

### Figures

![One failing run](figures/fig1_one_failure.png)

**Figure 1.** Estimated risk during one failing development run (forced drop), from a model that did not see its
initial state. The run shown is a disturbed failure whose alarm step equals the median.

![Share of runs alarmed by each step](figures/fig2_detected_over_time.png)

**Figure 2.** Share of failed runs detected, and of successful runs interrupted, by each step, on initial states
unseen in training (development set, 5% budget). Note the different vertical scales. Our detector is ahead of
the time limit before step 240; from step 240 the time limit, which catches every failure by construction, is
ahead.

### 3.1 Final test

320 unseen runs, 75 failures.

| Detector | Failures detected | Successful runs interrupted | Median alarm step |
|---|---|---|---|
| Time limit (step 240)* | 75/75 | 4.9% | 240 |
| Ours (robot readings) | 73/75 | 5.3% | 165 |
| Ours + policy features | 73/75 | 5.7% | 160 |

\*Added after the main comparison. A time limit detects every failure by construction, since failing means
reaching the last step.

Counting a missed failure as step 330, the readings detector alarms on average 57 steps (about 3 s) earlier than
the time limit (95% interval over tasks 16 to 80). Adding policy features gains a further 9.9 steps over the
readings detector (4.4 to 17.2).

Under the goal shift, successful runs are interrupted far more often than the 5% target (readings 7/57, 12%;
combined 9/57, 16%).

### 3.2 Unseen initial states, disturbances and tasks

Development set; detected / successful runs interrupted / median alarm step.

| Test | Time limit | Readings | Readings + images | GRU on readings |
|---|---|---|---|---|
| New initial states | 212/212, 4.3%, 240 | 207, 4.3%, 180 | 208, 3.8%, 175 | 203, 4.4%, 155 |
| Unseen tasks | 212/212, 4.7%, 240 | 209, 5.5%, 185 | 202, 9.6%, 185 | 208, 8.6%, 180 |
| Unseen object shift | 73/73, 1.4%, 240 | 71, 2.1%, 155 | 67, 2.3%, 165 | 70, 2.3%, 153 |
| Unseen forced drop | 56/56, 17.1%, 210 | 56, 4.7%, 145 | 56, 5.0%, 180 | 56, 21.4%, 108 |
| Unseen goal shift | 89/89, 2.4%, 235 | 82, 3.9%, 198 | 84, 4.4%, 193 | 83, 4.9%, 165 |

Adding images or using the GRU gave no consistent gain. The GRU alarms earlier but interrupts more successful
runs on unseen tasks and forced drop.

### 3.3 Comparison with a SAFE-style detector

| Test | Readings | SAFE-style MLP | SAFE-style LSTM |
|---|---|---|---|
| New initial states | 207/212, 4.3%, 180 | 210, 5.1%, 208 | 74, 7.9%, 80 |
| Unseen tasks | 209/212, 5.5%, 185 | 211, 3.7%, 215 | 87, 6.2%, 115 |
| Unseen object shift | 71/73, 2.1%, 155 | 73, 3.0%, 175 | 56, 8.0%, 98 |
| Unseen forced drop | 56/56, 4.7%, 145 | 56, 11.0%, 185 | 33, 2.9%, 140 |
| Unseen goal shift | 82/89, 3.9%, 198 | 88, 3.9%, 245 | 55, 4.1%, 235 |

On average over failed runs, the readings detector alarms 12 steps earlier than the SAFE-style MLP on new
initial states (1 to 25) and 30 on unseen tasks (15 to 47); the MLP misses slightly fewer failures. The LSTM
misses most failures; we have not established why.

### 3.4 Online operation

The readings detector runs beside the policy (NVIDIA A100). In an 80-run live pilot a check took 0.43 ms at the
median and 3.3 ms at worst, against 250 ms between checks. Replayed on the saved training runs one step at a
time, the online code reproduces the offline alarms exactly. For the combined variant, computing the features
took 93 ms at the median but up to 1.15 s, so it does not reliably meet the 250 ms interval. These times exclude
the policy's own inference.

## 4. Limitations

- Simulation only, one policy and one task suite.
- Almost all failures come from injected disturbances; only 3 of 212 development failures were undisturbed, so
  performance on natural failures is unknown.
- The detector raises an alarm and does not recover the run.
- Alarms typically come about 5 to 6 s after the disturbance.
- The SAFE comparison uses our reimplementation.
- Policy features for offline training were recomputed; 197 of 37,423 queries (0.5%) gave actions differing
  from the original run by more than 0.01.

## To do before submission

- Citations for pi0.5, LIBERO and SAFE; check every related-work claim against the papers.
- Figures: the setup, one failing run with its risk curve and alarm, detection against false alarms.
- Ranges for the unseen-data tables (`detect_intervals.py`).
- Real-robot results, or remove any mention of them.

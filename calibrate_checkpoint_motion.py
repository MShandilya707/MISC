#!/usr/bin/env python3
"""Simulation-only short controller probes on our independent nominal checkpoints.

No policy server, learned monitor, release command or recovery claim. Restores
each checkpoint before each five-step probe. Native contacts/poses are written
only to offline audit files; they never gate a probe or form a runtime feature.
Use only the project's own trusted selected_snapshots.pkl files.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import inspect
import json
import os
from pathlib import Path
import pickle
import random
import sys
import traceback

import checkpoint_portability_audit as provenance
import recovery_pilot as shared
import collect_independent_trunks as collector


PROBES = (('zero_delta', 0.0), ('z_input_005', 0.05), ('z_input_010', 0.10))
PROBE_STEPS = 5
DISPLACEMENT_LIMIT_M = 0.015


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def action_bounds(env, np):
    # OffScreenRenderEnv exposes the robosuite environment as .env; it does
    # not forward action_dim. Read the core environment's actual action spec.
    low, high = env.env.action_spec
    low, high = np.asarray(low, dtype=float), np.asarray(high, dtype=float)
    if (low.shape != (7,) or high.shape != (7,)
            or not np.isfinite(low).all() or not np.isfinite(high).all()
            or np.any(low >= high)):
        raise ValueError('Expected a finite seven-dimensional action specification')
    if not (np.array_equal(low, -np.ones(7))
            and np.array_equal(high, np.ones(7))):
        raise ValueError('Expected normalized pose/gripper action bounds in [-1,1]')
    return low, high


def inherited_gripper_command(trace, step, np):
    # The frozen policy's recorded outputs can slightly exceed advertised
    # bounds. Reuse the exact source command accepted during nominal execution;
    # clipping here would introduce a different gripper intervention.
    actions = np.asarray(trace['actions'])
    if actions.ndim != 2 or actions.shape[1] != 7 or not 1 <= step <= len(actions):
        raise ValueError('Invalid source action trace/checkpoint')
    grip = float(actions[step - 1, -1])
    if not np.isfinite(grip):
        raise ValueError('Nonfinite previous gripper command')
    return grip


def matched_displacement_difference(probe_positions, zero_positions, np):
    # A post-step stop can truncate a probe. Compare both trajectories at the
    # same elapsed offset, rather than subtract unequal-duration endpoints.
    offset = min(len(probe_positions), len(zero_positions)) - 1
    if offset < 1:
        raise ValueError('Need at least one executed step for matched comparison')
    delta = ((probe_positions[offset] - probe_positions[0])
             - (zero_positions[offset] - zero_positions[0]))
    return {'zero_comparison_offset_steps': offset,
            'eef_delta_minus_zero_at_matched_offset_m': np.asarray(delta).tolist()}


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True,
                        help='Completed independent_trunks_version=1 collection')
    parser.add_argument('--repo', type=Path, default=Path.home() / 'misc/openpi')
    parser.add_argument('--audit-module', type=Path,
                        default=Path(__file__).with_name('checkpoint_audit_v2.py'))
    parser.add_argument('--output', type=Path)
    return parser.parse_args()


def validate_collection(args):
    args.run = args.run.expanduser().resolve()
    collection = json.loads((args.run / 'report.json').read_text())
    if (collection.get('independent_trunks_version') != 1
            or not collection.get('completed')
            or not collection.get('all_available_replay_controls_match')
            or collection.get('restore_protocol') != shared.RESTORE
            or collection.get('suite') != 'libero_spatial'
            or collection.get('budget_steps_after_settling') != 220
            or collection.get('replan_steps') != 5):
        raise ValueError('Expected the completed, replay-checked independent nominal collection')
    if sha(collector.__file__) != collection['script_sha256']:
        raise ValueError('Collector changed since the source run')
    for filename, expected in collection['helper_sha256'].items():
        if sha(Path(__file__).with_name(filename)) != expected:
            raise ValueError('Source helper changed: ' + filename)
    # The original v2 report pins the checkout and evaluator as well as restore helper.
    source_args = argparse.Namespace(run=Path(collection['source_run']),
                                     repo=args.repo, audit_module=args.audit_module)
    source = provenance.validate_source(source_args)
    args.repo, args.audit_module = source_args.repo, source_args.audit_module
    if (sha(args.audit_module) != collection['helper_sha256']['checkpoint_audit_v2.py']
            or source['seed'] != collection['simulator_seed']
            or source['settle_steps'] != collection['settle_steps']
            or source['mujoco'] != collection['mujoco']
            or source['robosuite'] != collection['robosuite']):
        raise ValueError('Original audit and independent collection disagree')
    if not collection['episodes']:
        raise ValueError('No source episodes')
    return collection, source


def pose_metrics(positions, quaternions, gripper, np):
    delta = positions - positions[0]
    q = np.asarray(quaternions, dtype=float)
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    dots = np.clip(np.abs(q @ q[0]), 0.0, 1.0)
    return {'eef_final_delta_m': delta[-1].tolist(),
            'eef_max_displacement_m': float(np.linalg.norm(delta, axis=1).max()),
            'eef_max_orientation_change_rad': float((2 * np.arccos(dots)).max()),
            'gripper_final_qpos_delta': (gripper[-1] - gripper[0]).tolist()}


def runtime_packet(observation, trace, step, np):
    start = max(0, step - 5)
    return {'source_step': step,
            'eef_position_m': np.asarray(observation['robot0_eef_pos']).tolist(),
            'eef_quaternion_xyzw': np.asarray(observation['robot0_eef_quat']).tolist(),
            'gripper_qpos': np.asarray(observation['robot0_gripper_qpos']).tolist(),
            'history_steps': list(range(start, step + 1)),
            'history_eef_positions_m': trace['eef_positions'][start:step + 1].tolist(),
            'history_gripper_qpos': trace['gripper_positions'][start:step + 1].tolist(),
            'history_actions': trace['actions'][start:step].tolist(),
            'phase_annotation': 'unassessed',
            'correction_applicability': 'unassessed',
            'note': 'No grasp probability or deployable applicability gate is established'}


def probe(env, snapshot, z_input, grip, destination, goals, audit, spec,
          mujoco, np, imageio):
    observation = shared.restored_observation(env, snapshot, audit, spec, mujoco, np)
    if shared.observation_digest(observation, np) != snapshot['source_observation_sha256']:
        raise RuntimeError('Restored camera/proprio observations differ from source')
    model, data = audit.native_handles(env, mujoco)
    states, actions, positions, quaternions, fingers = [], [], [], [], []
    frames = {'agentview': [], 'wrist': []}
    stop_reason = 'probe_complete'
    with (destination / 'offline_audit.jsonl').open('w', encoding='utf-8') as log:
        for offset in range(PROBE_STEPS + 1):
            states.append(np.array(env.get_sim_state(), copy=True))
            positions.append(np.array(observation['robot0_eef_pos'], copy=True))
            quaternions.append(np.array(observation['robot0_eef_quat'], copy=True))
            fingers.append(np.array(observation['robot0_gripper_qpos'], copy=True))
            if not all(np.isfinite(value).all() for value in
                       (states[-1], positions[-1], quaternions[-1], fingers[-1])):
                raise RuntimeError('Nonfinite simulation/proprio state')
            if np.linalg.norm(quaternions[-1]) < 1e-12:
                raise RuntimeError('Invalid EEF quaternion')
            for camera, key in (('agentview', 'agentview_image'),
                                ('wrist', 'robot0_eye_in_hand_image')):
                frames[camera].append(np.ascontiguousarray(observation[key][::-1, ::-1]))
            # Offline audit only: no returned goal/contact value chooses an action.
            log.write(json.dumps(collector.offline_labels(
                env, goals, model, data, mujoco, np, offset),
                default=audit.json_default, allow_nan=False) + '\n')
            if offset and np.linalg.norm(positions[-1] - positions[0]) >= DISPLACEMENT_LIMIT_M:
                stop_reason = 'post_step_displacement_limit'
                break
            if offset == PROBE_STEPS:
                break
            if stop_reason == 'environment_done':
                break
            action = np.zeros(7, dtype=np.float64)
            action[2], action[-1] = z_input, grip
            observation, _, done, _ = env.step(action.tolist())
            actions.append(action)
            if done:
                stop_reason = 'environment_done'
    states, positions = np.stack(states), np.stack(positions)
    quaternions, fingers = np.stack(quaternions), np.stack(fingers)
    actions = np.asarray(actions).reshape((-1, 7))
    np.savez_compressed(str(destination / 'trace.npz'), states=states, actions=actions,
                        eef_positions=positions, eef_quaternions=quaternions,
                        gripper_positions=fingers)
    for camera, values in frames.items():
        imageio.mimwrite(str(destination / (camera + '.mp4')), values, fps=20)
        imageio.imwrite(str(destination / (camera + '_before.png')), values[0])
        imageio.imwrite(str(destination / (camera + '_after.png')), values[-1])
    row = {'z_action_input': z_input, 'gripper_command': grip,
           'steps': len(actions), 'stop_reason': stop_reason,
           'limit_is_post_step': True,
           'benchmark_success_at_end_offline': bool(env.check_success())}
    row.update(pose_metrics(positions, quaternions, fingers, np))
    audit.write_json(destination / 'report.json', row)
    return row, states, actions


def compare_probe_runs(left, right, np, atol):
    lr, ls, la = left
    rr, rs, ra = right
    same_shapes = ls.shape == rs.shape and la.shape == ra.shape
    state_error = float(np.max(np.abs(ls - rs))) if same_shapes else None
    action_error = float(np.max(np.abs(la - ra))) if same_shapes and la.size else None
    matched = (same_shapes and state_error <= atol
               and (action_error is None or action_error == 0)
               and lr['stop_reason'] == rr['stop_reason']
               and lr['benchmark_success_at_end_offline'] == rr['benchmark_success_at_end_offline'])
    return {'matched': bool(matched), 'max_state_error': state_error,
            'max_action_error': action_error}


def calibrate_episode(args, episode, collection, source, suite, output, audit,
                      ref, spec, mujoco, np, imageio):
    task_id, init_id = episode['task_id'], episode['init_state_id']
    name = 'task_{:02d}_init_{:03d}'.format(task_id, init_id)
    src = args.run / name
    saved_report = json.loads((src / 'report.json').read_text())
    if saved_report != episode or not episode['completed']:
        raise ValueError('Episode/top-level manifest mismatch: ' + name)
    if not episode['saved_checkpoints'] or not all(
            c['matched_within_tolerance'] and c['restored_observations_match']
            for c in episode['replay_controls']):
        raise ValueError('Episode lacks passing replay controls')
    with np.load(str(src / 'nominal_trace.npz'), allow_pickle=False) as saved:
        trace = {key: saved[key].copy() for key in saved.files}
    with (src / 'selected_snapshots.pkl').open('rb') as handle:
        snapshots = pickle.load(handle)
    if sorted(snapshots) != episode['saved_checkpoints']:
        raise ValueError('Snapshot/checkpoint coverage mismatch')
    env = None
    rows, annotations = [], []
    try:
        np.random.seed(collection['simulator_seed'])
        random.seed(collection['simulator_seed'])
        env, instruction = ref._get_libero_env(suite.get_task(task_id), 256,
                                              collection['simulator_seed'])
        env.reset()
        init_state = suite.get_task_init_states(task_id)[init_id]
        if hashlib.sha256(np.ascontiguousarray(init_state).tobytes()).hexdigest() != episode['init_state_sha256']:
            raise ValueError('Initial state assets changed')
        env.set_init_state(init_state)
        for _ in range(collection['settle_steps']):
            env.step(ref.LIBERO_DUMMY_ACTION)
        controller = env.robots[0].controller
        low, high = action_bounds(env, np)
        if type(controller).__name__ != 'OperationalSpaceController':
            raise ValueError('Unexpected controller/action dimensions')
        if getattr(controller, 'use_delta', None) is not True:
            raise ValueError('Expected delta-pose OSC; inspect controller before any probe')
        if (not np.array_equal(np.asarray(controller.input_min), -np.ones(6))
                or not np.array_equal(np.asarray(controller.input_max), np.ones(6))):
            raise ValueError('Expected normalized six-dimensional pose inputs in [-1,1]')
        if float(env.env.control_freq) != episode['control_frequency_hz']:
            raise ValueError('Control frequency changed')
        for label in ('output_min', 'output_max'):
            if not np.array_equal(np.asarray(getattr(controller, label)),
                                  np.asarray(episode['controller_' + label])):
                raise ValueError('Controller limits changed')
        case_dir = output / name
        case_dir.mkdir()
        (case_dir / 'controller_source.txt').write_text(
            inspect.getsource(type(controller)) + '\n' + inspect.getsource(controller.scale_action),
            encoding='utf-8')
        config = {'class': type(controller).__name__, 'control_frequency_hz': float(env.env.control_freq),
                  'environment_action_low': low.tolist(), 'environment_action_high': high.tolist()}
        for key in ('input_min', 'input_max', 'output_min', 'output_max',
                    'use_delta', 'control_delta', 'control_ori', 'impedance_mode'):
            value = getattr(controller, key, None)
            config[key] = value.tolist() if isinstance(value, np.ndarray) else value
        audit.write_json(case_dir / 'controller_config.json', config)
        goals = collector.geometry.simple_on_goals(env.env)
        _, source_hashes = collector.geometry.source_record(env.env)
        if source_hashes != episode['goal_implementation_sha256']:
            raise ValueError('Installed predicate implementation changed')
        for step, snapshot in sorted(snapshots.items()):
            if snapshot.get('policy_queue') != [] or step < 1 or step + PROBE_STEPS > 220:
                raise ValueError('Expected valid empty-queue checkpoint with previous gripper action')
            cp_dir = case_dir / 'step_{:03d}'.format(step)
            cp_dir.mkdir()
            observation = shared.restored_observation(env, snapshot, audit, spec, mujoco, np)
            if shared.observation_digest(observation, np) != snapshot['source_observation_sha256']:
                raise RuntimeError('Checkpoint observations do not match')
            packet = runtime_packet(observation, trace, step, np)
            packet['instruction'] = instruction
            packet['camera_paths'] = {
                camera: 'zero_delta_repeat_0/{}_before.png'.format(camera)
                for camera in ('agentview', 'wrist')}
            audit.write_json(cp_dir / 'runtime_packet.json', packet)
            # Revalidate the first five recorded nominal actions before probing.
            control = audit.replay(env, snapshot, shared.RESTORE,
                                   trace['actions'][step:step + PROBE_STEPS],
                                   trace['states'][step:step + PROBE_STEPS + 1],
                                   bool(episode['success'] and episode['steps'] <= step + PROBE_STEPS),
                                   spec, mujoco, np, source['atol'], cp_dir / 'nominal_replay.npz')
            audit.write_json(cp_dir / 'nominal_replay.json', control)
            if not control['matched_within_tolerance']:
                raise RuntimeError('Nominal five-step replay failed')
            grip = inherited_gripper_command(trace, step, np)
            zero_positions = None
            for probe_name, value in PROBES:
                runs = []
                for repeat in range(2):
                    destination = cp_dir / '{}_repeat_{}'.format(probe_name, repeat)
                    destination.mkdir()
                    runs.append(probe(env, snapshot, value, grip, destination, goals,
                                      audit, spec, mujoco, np, imageio))
                duplicate = compare_probe_runs(runs[0], runs[1], np, source['atol'])
                row = dict(runs[0][0], task_id=task_id, init_state_id=init_id,
                           checkpoint_step=step, probe=probe_name, duplicate_control=duplicate,
                           nominal_replay_matches=True,
                           inherited_gripper_outside_advertised_bounds=bool(grip < low[-1] or grip > high[-1]),
                           gripper_input_handling='exact recorded command, without extra clipping')
                with np.load(str(cp_dir / (probe_name + '_repeat_0') / 'trace.npz'),
                             allow_pickle=False) as saved:
                    probe_positions = saved['eef_positions'].copy()
                if probe_name == 'zero_delta':
                    zero_positions = probe_positions
                row.update(matched_displacement_difference(probe_positions, zero_positions, np))
                rows.append(row)
                audit.write_json(cp_dir / (probe_name + '_summary.json'), row)
                print('task={} init={} step={} probe={} displacement_mm={:.3f} repeat_match={} stop={}'.format(
                    task_id, init_id, step, probe_name, row['eef_max_displacement_m'] * 1000,
                    duplicate['matched'], row['stop_reason']), flush=True)
                if not duplicate['matched']:
                    raise RuntimeError('Duplicate probe mismatch; stop before interpreting calibration')
            annotations.append({'task_id': task_id, 'init_state_id': init_id, 'step': step,
                                'phase': 'unassessed', 'grasp_evidence': '',
                                'withdraw_retry_applicability': 'unassessed',
                                'evidence_and_uncertainty': '',
                                'runtime_packet': str((cp_dir / 'runtime_packet.json').relative_to(output))})
    finally:
        if env is not None:
            env.close()
    return rows, annotations


def main():
    args = arguments()
    collection, source = validate_collection(args)
    os.environ.setdefault('LIBERO_CONFIG_PATH', str(Path.home() / 'misc/libero-config'))
    os.environ.setdefault('MUJOCO_GL', 'egl')
    os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')
    sys.path.insert(0, str(args.repo / 'third_party/libero'))
    import imageio
    import mujoco
    import numpy as np
    import robosuite
    from libero.libero import benchmark
    if mujoco.__version__ != collection['mujoco'] or robosuite.__version__ != collection['robosuite']:
        raise ValueError('Simulator versions changed')
    audit = provenance.load_helper(args.audit_module)
    ref, ref_hash = audit.load_reference(args.repo)
    if ref_hash != source['upstream_evaluator_sha256']:
        raise ValueError('Upstream evaluator changed')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    output = (args.output or Path.home() / 'misc/runs' / ('motion_calibration_' + stamp)).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'motion_calibration_version': 2, 'completed': False, 'source_run': str(args.run),
              'script_sha256': sha(__file__), 'source_report_sha256': sha(args.run / 'report.json'),
              'probe_steps': PROBE_STEPS, 'probes': PROBES, 'repeat_count': 2,
              'post_step_displacement_limit_m': DISPLACEMENT_LIMIT_M,
              'gripper_behavior': 'repeat the last nominal gripper command; no deliberate release',
              'gripper_input_handling': 'exact recorded finite command, without extra clipping; log advertised-bound exceedances',
              'zero_comparison': 'same elapsed offset for both traces, including truncated probes',
              'scope': 'simulation controller characterization; no autonomous applicability gate or recovery efficacy',
              'rows': [], 'annotations_pending': True}
    audit.write_json(output / 'report.json', report)
    print('Output: {}'.format(output), flush=True)
    try:
        suite = benchmark.get_benchmark_dict()[collection['suite']]()
        spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
        annotations = []
        for episode in collection['episodes']:
            rows, pending = calibrate_episode(args, episode, collection, source, suite,
                                              output, audit, ref, spec, mujoco, np, imageio)
            report['rows'].extend(rows)
            annotations.extend(pending)
            audit.write_json(output / 'report.json', report)
        with (output / 'applicability_review.csv').open('w', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(annotations[0]))
            writer.writeheader()
            writer.writerows(annotations)
        report['completed'] = True
        report['all_duplicate_controls_match'] = all(r['duplicate_control']['matched'] for r in report['rows'])
        report['any_displacement_limit_reached'] = any(
            r['stop_reason'] == 'post_step_displacement_limit' for r in report['rows'])
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    finally:
        audit.write_json(output / 'report.json', report)
    print('CALIBRATION COMPLETE: {} checkpoint/probe cells. No response applicability or rescue claim.'.format(
        len(report['rows'])), flush=True)
    print('Report: {}'.format(output / 'report.json'), flush=True)


if __name__ == '__main__':
    main()

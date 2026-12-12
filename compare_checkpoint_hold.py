#!/usr/bin/env python3
"""Compare zero delta and a bounded fixed-anchor pose candidate in simulation.

Reuses the unchanged motion-calibration episode driver (restore/provenance,
nominal replay, duplicate controls and logging) with a new probe callback.
Only PROBES and probe are configured in memory; no existing source is patched.
No policy server, task-recovery trial, grasp detector or human-wait guarantee.
"""

import argparse
from datetime import datetime, timezone
import inspect
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback

import calibrate_checkpoint_motion as base


MODES = ('zero_delta', 'fixed_anchor')
STEPS = 5
TRANSLATION_INPUT_NORM_CAP = 0.2
ROTATION_INPUT_NORM_CAP = 0.2
ORIENTATION_REFRESH_RAD = 1e-6
# robosuite 1.4.1 quat2mat explicitly casts its quaternion to float32.
# Eight float32 epsilons allow that arithmetic error; this is a matrix-element
# tolerance, not an allowed physical pose drift or a relaxed replay threshold.
ORIENTATION_MATRIX_ATOL = 8 * 1.1920928955078125e-7


def limit_norm(vector, cap, np):
    norm = float(np.linalg.norm(vector))
    return vector * min(1.0, cap / norm) if norm else vector.copy()


def orientation_diagnostics(helper, Rotation, np):
    errors = {'left': 0., 'right': 0.}
    cases = (([.23, -.31, .17], [.013, -.021, .008]),
             ([-.41, .19, .37], [-.017, .009, .023]),
             ([.11, .43, -.29], [.019, .015, -.011]))
    for angles, change in cases:
        current = Rotation.from_euler('xyz', angles).as_matrix()
        delta = np.asarray(change)
        actual = np.asarray(helper(delta, current))
        if actual.shape != (3, 3) or not np.isfinite(actual).all():
            raise ValueError('Installed orientation helper returned an invalid matrix')
        update = Rotation.from_rotvec(delta).as_matrix()
        for name, expected in (('left', update @ current), ('right', current @ update)):
            errors[name] = max(errors[name], float(np.max(np.abs(actual - expected))))
    return {'matrix_element_atol': ORIENTATION_MATRIX_ATOL,
            'tested_rotations': len(cases), 'maximum_matrix_errors': errors}


def orientation_convention(helper, Rotation, np, diagnostics=None):
    diagnostics = diagnostics or orientation_diagnostics(helper, Rotation, np)
    matches = [name for name, error in diagnostics['maximum_matrix_errors'].items()
               if error <= ORIENTATION_MATRIX_ATOL]
    if len(matches) != 1:
        raise ValueError('Unrecognized/ambiguous orientation update: errors={} tolerance={}'.format(
            diagnostics['maximum_matrix_errors'], ORIENTATION_MATRIX_ATOL))
    return matches[0]


def feedback_action(observation, anchor_position, anchor_quaternion, grip,
                    convention, Rotation, np):
    current = np.asarray(observation['robot0_eef_pos'], dtype=float)
    current_q = np.asarray(observation['robot0_eef_quat'], dtype=float)
    if (current.shape != (3,) or current_q.shape != (4,)
            or not np.isfinite(current).all() or not np.isfinite(current_q).all()
            or np.linalg.norm(current_q) < 1e-12 or not np.isfinite(grip)):
        raise ValueError('Invalid runtime proprioception or inherited gripper input')
    target_r, current_r = Rotation.from_quat(anchor_quaternion), Rotation.from_quat(current_q)
    relative = target_r * current_r.inv() if convention == 'left' else current_r.inv() * target_r
    rotation_delta = relative.as_rotvec()
    refresh = bool(np.linalg.norm(rotation_delta) < 1e-10)
    if refresh:
        # Installed OSC skips orientation-goal refresh for exactly zero delta.
        # A logged 1 microradian offset updates the old goal through normal
        # action input. This is approximate pose anchoring, not exact locking.
        rotation_delta = np.array([ORIENTATION_REFRESH_RAD, 0., 0.])
    pos_input = (np.asarray(anchor_position) - current) / 0.05
    rot_input = rotation_delta / 0.5
    action = np.concatenate((limit_norm(pos_input, TRANSLATION_INPUT_NORM_CAP, np),
                             limit_norm(rot_input, ROTATION_INPUT_NORM_CAP, np), [grip]))
    return action, {'orientation_refresh_offset_used': refresh,
                    'translation_input_capped': bool(np.linalg.norm(pos_input) > TRANSLATION_INPUT_NORM_CAP),
                    'rotation_input_capped': bool(np.linalg.norm(rot_input) > ROTATION_INPUT_NORM_CAP)}


def hold_probe(env, snapshot, mode, grip, destination, goals, audit, spec,
               mujoco, np, imageio):
    from scipy.spatial.transform import Rotation
    if mode not in MODES:
        raise ValueError('Unknown hold mode')
    obs = base.shared.restored_observation(env, snapshot, audit, spec, mujoco, np)
    if base.shared.observation_digest(obs, np) != snapshot['source_observation_sha256']:
        raise RuntimeError('Restored observations differ from source')
    controller = env.robots[0].controller
    if (controller.impedance_mode != 'fixed' or not controller.use_delta or not controller.use_ori
            or not np.array_equal(controller.output_max, [.05, .05, .05, .5, .5, .5])
            or not np.array_equal(controller.output_min, [-.05, -.05, -.05, -.5, -.5, -.5])
            or controller.position_limits is not None or controller.orientation_limits is not None):
        raise ValueError('Unexpected pose controller/scaling; no hold action executed')
    helper = controller.set_goal.__func__.__globals__['set_goal_orientation']
    (destination / 'orientation_helper.txt').write_text(inspect.getsource(helper), encoding='utf-8')
    diagnostics = orientation_diagnostics(helper, Rotation, np)
    audit.write_json(destination / 'orientation_preflight.json', diagnostics)
    convention = orientation_convention(helper, Rotation, np, diagnostics)
    anchor_pos = np.array(obs['robot0_eef_pos'], copy=True)
    anchor_q = np.array(obs['robot0_eef_quat'], copy=True)
    # Check inversion against the installed pure helper before executing motion.
    test_obs = dict(obs)
    test_obs['robot0_eef_quat'] = (Rotation.from_rotvec([.002, -.003, .001]) * Rotation.from_quat(anchor_q)).as_quat()
    test_action, _ = feedback_action(test_obs, anchor_pos, anchor_q, grip, convention, Rotation, np)
    predicted = helper(test_action[3:6] * .5, Rotation.from_quat(test_obs['robot0_eef_quat']).as_matrix())
    inverse_error = float(np.max(np.abs(predicted - Rotation.from_quat(anchor_q).as_matrix())))
    if inverse_error > ORIENTATION_MATRIX_ATOL:
        raise RuntimeError('Rotation-feedback inversion does not match installed helper')
    model, data = audit.native_handles(env, mujoco)
    states, actions, positions, quats, fingers, flags = [], [], [], [], [], []
    frames = {'agentview': [], 'wrist': []}
    stop = 'probe_complete'
    with (destination / 'offline_audit.jsonl').open('w', encoding='utf-8') as log:
        for offset in range(STEPS + 1):
            states.append(np.array(env.get_sim_state(), copy=True))
            positions.append(np.array(obs['robot0_eef_pos'], copy=True))
            quats.append(np.array(obs['robot0_eef_quat'], copy=True))
            fingers.append(np.array(obs['robot0_gripper_qpos'], copy=True))
            if not all(np.isfinite(v).all() for v in (states[-1], positions[-1], quats[-1], fingers[-1])):
                raise RuntimeError('Nonfinite simulation/proprio state')
            if np.linalg.norm(quats[-1]) < 1e-12:
                raise RuntimeError('Invalid EEF quaternion')
            for camera, key in (('agentview', 'agentview_image'), ('wrist', 'robot0_eye_in_hand_image')):
                frames[camera].append(np.ascontiguousarray(obs[key][::-1, ::-1]))
            log.write(json.dumps(base.collector.offline_labels(
                env, goals, model, data, mujoco, np, offset),
                default=audit.json_default, allow_nan=False) + '\n')
            if offset and np.linalg.norm(positions[-1] - anchor_pos) >= base.DISPLACEMENT_LIMIT_M:
                stop = 'post_step_displacement_limit'
                break
            if stop == 'environment_done' or offset == STEPS:
                break
            if mode == 'fixed_anchor':
                action, diagnostic = feedback_action(obs, anchor_pos, anchor_q, grip, convention, Rotation, np)
            else:
                action = np.zeros(7); action[-1] = grip
                diagnostic = {'orientation_refresh_offset_used': False,
                              'translation_input_capped': False, 'rotation_input_capped': False}
            flags.append(diagnostic)
            obs, _, done, _ = env.step(action.tolist())
            actions.append(action.copy())
            if done:
                stop = 'environment_done'
    states, positions, quats, fingers = map(np.stack, (states, positions, quats, fingers))
    actions = np.asarray(actions).reshape((-1, 7))
    np.savez_compressed(str(destination / 'trace.npz'), states=states, actions=actions,
                        eef_positions=positions, eef_quaternions=quats, gripper_positions=fingers)
    for camera, values in frames.items():
        imageio.mimwrite(str(destination / (camera + '.mp4')), values, fps=20)
        imageio.imwrite(str(destination / (camera + '_before.png')), values[0])
        imageio.imwrite(str(destination / (camera + '_after.png')), values[-1])
    audit.write_json(destination / 'action_diagnostics.json', flags)
    row = {'mode': mode, 'gripper_command': grip, 'steps': len(actions), 'stop_reason': stop,
           'limit_is_post_step': True, 'benchmark_success_at_end_offline': bool(env.check_success()),
           'anchor_position_m': anchor_pos.tolist(), 'anchor_quaternion_xyzw': anchor_q.tolist(),
           'orientation_convention': convention,
           'orientation_inverse_matrix_error': inverse_error,
           'approximate_terminal_eef_speed_m_s': float(np.linalg.norm(positions[-1] - positions[-2]) * 20),
           'capped_translation_steps': sum(f['translation_input_capped'] for f in flags),
           'capped_rotation_steps': sum(f['rotation_input_capped'] for f in flags),
           'orientation_refresh_steps': sum(f['orientation_refresh_offset_used'] for f in flags)}
    row.update(base.pose_metrics(positions, quats, fingers, np))
    audit.write_json(destination / 'report.json', row)
    return row, states, actions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--baseline-calibration', type=Path, default=Path.home() /
                        'misc/runs/motion_calibration_20261212T133356_338516Z')
    parser.add_argument('--repo', type=Path, default=Path.home() / 'misc/openpi')
    parser.add_argument('--audit-module', type=Path, default=Path(__file__).with_name('checkpoint_audit_v2.py'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    baseline = json.loads((args.baseline_calibration.expanduser() / 'report.json').read_text())
    if not baseline['completed'] or baseline.get('motion_calibration_version') != 2:
        raise ValueError('Expected completed version-2 motion calibration')
    if base.sha(base.__file__) != baseline['script_sha256']:
        raise ValueError('Shared motion driver differs from reviewed calibration')
    collection, source = base.validate_collection(args)
    if base.sha(args.run / 'report.json') != baseline['source_report_sha256']:
        raise ValueError('Hold and baseline must use the same source collection')
    for key, value in (('LIBERO_CONFIG_PATH', str(Path.home() / 'misc/libero-config')),
                       ('MUJOCO_GL', 'egl'), ('PYOPENGL_PLATFORM', 'egl')):
        os.environ.setdefault(key, value)
    sys.path.insert(0, str(args.repo / 'third_party/libero'))
    import imageio
    import mujoco
    import numpy as np
    import robosuite
    from libero.libero import benchmark
    if mujoco.__version__ != collection['mujoco'] or robosuite.__version__ != collection['robosuite']:
        raise ValueError('Simulator versions changed')
    audit = base.provenance.load_helper(args.audit_module)
    ref, evaluator_hash = audit.load_reference(args.repo)
    if evaluator_hash != source['upstream_evaluator_sha256']:
        raise ValueError('Upstream evaluator changed')
    code_dir = Path(__file__).resolve().parent
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=str(code_dir),
                            check=True, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(['git', 'status', '--porcelain'], cwd=str(code_dir),
                           check=True, capture_output=True, text=True).stdout.strip()
    if dirty:
        raise ValueError('Commit the code before running the hold comparison')
    output = (args.output or Path.home() / 'misc/runs' / ('hold_comparison_' +
              datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ'))).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'hold_comparison_version': 1, 'completed': False, 'git_commit': commit, 'git_dirty': False,
              'execution_host': platform.node(), 'python_version': sys.version,
              'script_sha256': base.sha(__file__), 'shared_driver_sha256': base.sha(base.__file__),
              'source_collection_report_sha256': base.sha(args.run / 'report.json'),
              'source_run': str(args.run), 'baseline_calibration': str(args.baseline_calibration),
              'modes': MODES, 'steps_per_probe': STEPS, 'repeat_count': 2,
              'translation_input_norm_cap': TRANSLATION_INPUT_NORM_CAP,
              'rotation_input_norm_cap': ROTATION_INPUT_NORM_CAP,
              'orientation_refresh_offset_rad': ORIENTATION_REFRESH_RAD,
              'orientation_matrix_element_atol': ORIENTATION_MATRIX_ATOL,
              'post_step_displacement_limit_m': base.DISPLACEMENT_LIMIT_M,
              'scope': 'short simulation hold candidate; no recovery or deployable wait validation', 'rows': []}
    audit.write_json(output / 'report.json', report)
    print('Output: {}'.format(output), flush=True)
    # Explicit configuration of the unchanged episode driver for this process.
    base.PROBES = tuple((mode, mode) for mode in MODES)
    base.probe = hold_probe
    try:
        suite = benchmark.get_benchmark_dict()[collection['suite']]()
        spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
        for episode in collection['episodes']:
            rows, _ = base.calibrate_episode(args, episode, collection, source, suite,
                                             output, audit, ref, spec, mujoco, np, imageio)
            report['rows'].extend(rows)
            audit.write_json(output / 'report.json', report)
        report['completed'] = True
        report['all_duplicate_controls_match'] = all(r['duplicate_control']['matched'] for r in report['rows'])
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    finally:
        audit.write_json(output / 'report.json', report)
    print('HOLD COMPARISON COMPLETE: {} cells. Inspect motion, contacts and caps; completion is not validation.'.format(
        len(report['rows'])), flush=True)
    print('Report: {}'.format(output / 'report.json'), flush=True)


if __name__ == '__main__':
    main()

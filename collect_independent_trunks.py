#!/usr/bin/env python3
"""Collect four nominal LIBERO development episodes with richer audit logging.

Uses initial-state indices 1 and 2 of Spatial tasks 4 and 7 by default.
No recovery, monitor training, robot connection or dependency changes.
Requires this project's seeded policy server on 127.0.0.1:18765 and adjacent
original audit/pilot/geometry helper files. Simulator objects are offline labels.
This output is NOT a v2 audit run accepted by the older recovery_pilot.py.
"""

import argparse
import collections
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import pickle
import random
import sys

import checkpoint_portability_audit as provenance
import inspect_pilot_goals as geometry
import recovery_pilot as shared


CHECKPOINTS = {4: (45, 75), 7: (35, 75)}


def request_seed(task_id, init_id, step):
    value = 'misc-independent-trunks-v1:{}:{}:{}'.format(task_id, init_id, step)
    return int.from_bytes(hashlib.sha256(value.encode()).digest()[:4], 'little')


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-run', type=Path, required=True,
                        help='The original completed checkpoint_audit_v2 run')
    parser.add_argument('--reference-pilot', type=Path, default=Path.home() /
                        'misc/runs/recovery_pilot_20261211T161127_798864Z')
    parser.add_argument('--repo', type=Path, default=Path.home() / 'misc/openpi')
    parser.add_argument('--audit-module', type=Path,
                        default=Path(__file__).with_name('checkpoint_audit_v2.py'))
    parser.add_argument('--init-state-ids', nargs='+', type=int, default=[1, 2])
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=18765)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if len(set(args.init_state_ids)) != len(args.init_state_ids) or any(
            value < 1 for value in args.init_state_ids):
        parser.error('Use distinct initial-state indices >= 1; index 0 is existing pilot data')
    args.run = args.source_run
    return args


def offline_labels(env, goals, model, data, mujoco, np, step):
    before = data.time
    names = {str(name) for goal in goals for name in goal[1:]}
    poses = geometry.named_positions(env.env, model, data, names, mujoco)
    components = []
    for goal in goals:
        left, right = goal[1:]
        # This collector accepts only ObjectState/ObjectState `on`, whose
        # installed implementation was inspected in goal_inspection_*.
        left_state = env.env.object_states_dict[left]
        right_state = env.env.object_states_dict[right]
        if (left_state.object_state_type != 'object'
                or right_state.object_state_type != 'object'):
            raise ValueError('This collector only supports object-on-object audit components')
        delta = np.asarray(poses[left]['position_m']) - np.asarray(poses[right]['position_m'])
        components.append({'goal': list(goal),
                           'actual_predicate': bool(env.env._eval_predicate(goal)),
                           'bowl_or_subject_above_support_center': bool(delta[2] >= 0),
                           'object_contact': bool(right_state.check_contact(left_state)),
                           'horizontal_center_distance_m': float(np.linalg.norm(delta[:2])),
                           'body_center_delta_m': delta.tolist()})
    if data.time != before:
        raise RuntimeError('Offline labels unexpectedly advanced simulator time')
    return {'step': step, 'sim_time_s': float(data.time),
            'benchmark_success': bool(env.check_success()),
            'goal_components': components, 'object_poses': poses,
            'contacts': geometry.goal_contacts(model, data, names, mujoco)}


def collect_episode(args, source, suite, task_id, init_id, output, client, ref,
                    audit, spec, mujoco, np, imageio):
    case_dir = output / 'task_{:02d}_init_{:03d}'.format(task_id, init_id)
    case_dir.mkdir()
    env = None
    result = {'task_id': task_id, 'init_state_id': init_id,
              'requested_checkpoints': list(CHECKPOINTS[task_id]),
              'saved_checkpoints': [], 'replay_controls': [], 'completed': False}
    audit.write_json(case_dir / 'report.json', result)
    try:
        np.random.seed(source['seed'])
        random.seed(source['seed'])
        task = suite.get_task(task_id)
        env, instruction = ref._get_libero_env(task, 256, source['seed'])
        result['instruction'] = instruction
        env.reset()
        init_states = suite.get_task_init_states(task_id)
        if init_id >= len(init_states):
            raise ValueError('Requested initial-state index is not available')
        result['init_state_sha256'] = hashlib.sha256(
            np.ascontiguousarray(init_states[init_id]).tobytes()).hexdigest()
        env.set_init_state(init_states[init_id])
        for _ in range(source['settle_steps']):
            observation, _, done, _ = env.step(ref.LIBERO_DUMMY_ACTION)
            if done:
                raise RuntimeError('Environment ended during initial settling')
        controller = env.robots[0].controller
        if type(controller).__name__ != 'OperationalSpaceController':
            raise RuntimeError('Unexpected controller')
        result['controller_output_min'] = np.asarray(controller.output_min).tolist()
        result['controller_output_max'] = np.asarray(controller.output_max).tolist()
        goals = geometry.simple_on_goals(env.env)
        result['goals'] = goals
        installed_source, source_hashes = geometry.source_record(env.env)
        result['goal_implementation_sha256'] = source_hashes
        (case_dir / 'installed_goal_source.txt').write_text(installed_source, encoding='utf-8')
        model, data = audit.native_handles(env, mujoco)
        result['model_fingerprint'] = audit.model_fingerprint(model)
        result['control_frequency_hz'] = float(env.env.control_freq)
        if result['control_frequency_hz'] != 20:
            raise RuntimeError('Expected the existing 20 Hz evaluation convention')
        queue = collections.deque()
        states, actions, eef_positions, eef_quats, gripper_positions = [], [], [], [], []
        agent_frames, wrist_frames, query_records = [], [], []
        snapshots = {}
        success = bool(env.check_success())
        stop_reason = 'already_successful_initial' if success else 'deadline'
        with (case_dir / 'offline_audit.jsonl').open('w', encoding='utf-8') as log:
            for step in range(221):
                state = env.get_sim_state().copy()
                if not np.isfinite(state).all():
                    raise RuntimeError('Nonfinite nominal state')
                states.append(state)
                eef_positions.append(np.array(observation['robot0_eef_pos'], copy=True))
                eef_quats.append(np.array(observation['robot0_eef_quat'], copy=True))
                gripper_positions.append(np.array(observation['robot0_gripper_qpos'], copy=True))
                if not all(np.isfinite(value).all() for value in
                           (eef_positions[-1], eef_quats[-1], gripper_positions[-1])):
                    raise RuntimeError('Nonfinite robot observations')
                agent_frames.append(np.array(observation['agentview_image'], copy=True))
                wrist_frames.append(np.array(observation['robot0_eye_in_hand_image'], copy=True))
                labels = offline_labels(env, goals, model, data, mujoco, np, step)
                log.write(json.dumps(labels, default=audit.json_default, allow_nan=False) + '\n')
                if step in CHECKPOINTS[task_id] and not success and step < 220:
                    if queue:
                        raise RuntimeError('Checkpoint is not at an empty action-queue boundary')
                    snapshots[step] = audit.capture(env, spec, mujoco, np)
                    snapshots[step]['source_observation_sha256'] = shared.observation_digest(observation, np)
                    snapshots[step]['policy_queue'] = []
                if success or stop_reason == 'environment_done' or step == 220:
                    break
                if not queue:
                    seed = request_seed(task_id, init_id, step)
                    inputs = shared.request(observation, instruction, seed, ref, np)
                    response = client.infer(inputs)
                    if (response.get('misc_seed_protocol') != shared.PROTOCOL
                            or response.get('misc_policy_seed') != seed):
                        raise RuntimeError('Policy server did not acknowledge the requested RNG key')
                    chunk = np.asarray(response['actions'])
                    if (chunk.ndim != 2 or chunk.shape[0] < 5 or chunk.shape[1] != 7
                            or not np.isfinite(chunk).all()):
                        raise RuntimeError('Invalid policy action chunk')
                    query_records.append({'step': step, 'policy_seed': seed,
                                          'input_sha256': shared.input_digest(inputs, np)})
                    queue.extend(chunk[:5].copy())
                action = queue.popleft()
                observation, _, done, _ = env.step(action.tolist())
                actions.append(np.array(action, copy=True))
                success = bool(env.check_success())
                if success:
                    stop_reason = 'benchmark_success'
                elif done:
                    stop_reason = 'environment_done'
        actions = np.asarray(actions).reshape((-1, 7))
        states = np.stack(states)
        result.update({'success': success, 'steps': len(actions), 'stop_reason': stop_reason,
                       'saved_checkpoints': sorted(snapshots), 'policy_queries': query_records,
                       'checkpoint_coverage': [
                           {'step': step, 'saved': step in snapshots,
                            'reason': 'captured' if step in snapshots else
                            'episode ended or benchmark success occurred at/before checkpoint'}
                           for step in CHECKPOINTS[task_id]]})
        np.savez_compressed(str(case_dir / 'nominal_trace.npz'), actions=actions, states=states,
                            eef_positions=np.stack(eef_positions), eef_quaternions=np.stack(eef_quats),
                            gripper_positions=np.stack(gripper_positions))
        # Preserve raw policy camera arrays as well as lossy review videos.
        np.savez_compressed(str(case_dir / 'raw_rgb.npz'),
                            agentview=np.stack(agent_frames), wrist=np.stack(wrist_frames))
        for camera, frames in (('agentview', agent_frames), ('wrist', wrist_frames)):
            imageio.mimwrite(str(case_dir / (camera + '.mp4')),
                            [np.ascontiguousarray(frame[::-1, ::-1]) for frame in frames], fps=20)
        with (case_dir / 'selected_snapshots.pkl').open('wb') as handle:
            pickle.dump(snapshots, handle, protocol=4)
        audit.write_json(case_dir / 'report.json', result)
        for step, snapshot in sorted(snapshots.items()):
            # Check raw restored observations before replaying the fixed tail.
            restored = shared.restored_observation(env, snapshot, audit, spec, mujoco, np)
            matches = shared.observation_digest(restored, np) == snapshot['source_observation_sha256']
            if not matches:
                raise RuntimeError('Restored checkpoint observations differ from the nominal prefix')
            control = audit.replay(env, snapshot, shared.RESTORE, actions[step:], states[step:],
                                   success, spec, mujoco, np, source['atol'],
                                   case_dir / 'replay_{:03d}.npz'.format(step))
            control.update({'step': step, 'restored_observations_match': matches})
            result['replay_controls'].append(control)
            audit.write_json(case_dir / 'report.json', result)
            if not control['matched_within_tolerance']:
                raise RuntimeError('Recorded-action replay failed; inspect this episode before branching')
        result['completed'] = True
        print('task={} init={} success={} steps={} checkpoints={} replay={}/{}'.format(
            task_id, init_id, success, len(actions), sorted(snapshots),
            sum(c['matched_within_tolerance'] for c in result['replay_controls']),
            len(snapshots)), flush=True)
    finally:
        try:
            if env is not None:
                env.close()
        finally:
            audit.write_json(case_dir / 'report.json', result)
    return result


def main():
    args = arguments()
    source = provenance.validate_source(args)
    if (source['suite'] != 'libero_spatial' or source['init_state_id'] != 0
            or source['replan_steps'] != 5 or source['settle_steps'] != 10):
        raise ValueError('Expected the original Spatial/initial-0/five-step source configuration')
    pilot = json.loads((args.reference_pilot.expanduser() / 'report.json').read_text())
    if (not pilot.get('completed') or Path(pilot['source_run']).resolve() != args.run
            or pilot['script_sha256'] != hashlib.sha256(Path(shared.__file__).read_bytes()).hexdigest()):
        raise ValueError('Reference pilot/helper/source identity mismatch')
    os.environ.setdefault('LIBERO_CONFIG_PATH', str(Path.home() / 'misc/libero-config'))
    os.environ.setdefault('MUJOCO_GL', 'egl')
    os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')
    sys.path.insert(0, str(args.repo / 'third_party/libero'))
    import imageio
    import mujoco
    import numpy as np
    import robosuite
    from libero.libero import benchmark
    from openpi_client.websocket_client_policy import WebsocketClientPolicy
    if mujoco.__version__ != source['mujoco'] or robosuite.__version__ != source['robosuite']:
        raise RuntimeError('Simulator versions changed')
    audit = provenance.load_helper(args.audit_module)
    ref, source_hash = audit.load_reference(args.repo)
    if source_hash != source['upstream_evaluator_sha256']:
        raise RuntimeError('Upstream evaluator changed')
    client = WebsocketClientPolicy(host=args.host, port=args.port)
    metadata = client.get_server_metadata()
    for key in ('misc_seed_protocol', 'misc_config', 'misc_checkpoint',
                'misc_policy_source_sha256', 'misc_adapter_sha256'):
        if key not in metadata or metadata[key] != pilot['server_metadata'].get(key):
            raise RuntimeError('Seeded server differs from the previous pilot: ' + key)
    if metadata['misc_seed_protocol'] != shared.PROTOCOL:
        raise RuntimeError('Use the seeded policy server, not an ordinary openpi server')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    output = (args.output or Path.home() / 'misc/runs' / ('independent_trunks_' + stamp)).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'independent_trunks_version': 1, 'source_run': str(args.run),
              'completed': False, 'suite': source['suite'], 'initial_state_ids': args.init_state_ids,
              'simulator_seed': source['seed'], 'server_metadata': metadata,
              'mujoco': mujoco.__version__, 'robosuite': robosuite.__version__,
              'restore_protocol': shared.RESTORE, 'budget_steps_after_settling': 220,
              'settle_steps': 10, 'replan_steps': 5, 'episodes': [],
              'recording': {'raw_rgb': 'raw simulator orientation; uint8 arrays',
                            'mp4': 'both axes flipped, as in policy preprocessing; 20 fps'},
              'helper_sha256': {Path(path).name: hashlib.sha256(Path(path).read_bytes()).hexdigest()
                                for path in (args.audit_module, shared.__file__, provenance.__file__, geometry.__file__)},
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'limitations': ['development tasks only; no task-generalization result',
                              'different initial-state indices are not a statistical independence guarantee',
                              'no perturbations, recovery strategy or learned monitor tested',
                              'no new seed-request replay or cross-process audit',
                              'benchmark success does not imply gripper release or stable placement']}
    audit.write_json(output / 'report.json', report)
    print('Output: {}'.format(output), flush=True)
    suite = benchmark.get_benchmark_dict()[source['suite']]()
    spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
    for task_id in sorted(CHECKPOINTS):
        for init_id in args.init_state_ids:
            result = collect_episode(args, source, suite, task_id, init_id, output, client,
                                     ref, audit, spec, mujoco, np, imageio)
            report['episodes'].append(result)
            audit.write_json(output / 'report.json', report)
    controls = [c for episode in report['episodes'] for c in episode['replay_controls']]
    report['completed'] = True
    report['replay_controls_checked'] = len(controls)
    report['all_available_replay_controls_match'] = bool(controls) and all(
        c['matched_within_tolerance'] and c['restored_observations_match'] for c in controls)
    audit.write_json(output / 'report.json', report)
    print('NOMINAL COLLECTION COMPLETE: {} episodes; {}/{} available replays matched.'.format(
        len(report['episodes']), sum(c['matched_within_tolerance'] for c in controls), len(controls)), flush=True)
    print('No intervention benefit, five-status labels, calibration or novelty established.', flush=True)
    print('Report: {}'.format(output / 'report.json'), flush=True)


if __name__ == '__main__':
    main()

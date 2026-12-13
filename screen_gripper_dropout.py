#!/usr/bin/env python3
"""Bounded transient gripper-close dropout pilot; simulation development only.

Four predeclared source cases, clean/5/15-step conditions, two deterministic
repeats each. Clean queries must reproduce saved nominal data before a source
case receives a fault. The fault is offline experimental metadata, not a VLA
input or a ground-truth failure label. No recovery strategy or training runs.
"""

import argparse
import collections
from datetime import datetime, timezone
import inspect
import json
import os
from pathlib import Path
import pickle
import platform
import random
import subprocess
import sys
import traceback

import calibrate_checkpoint_motion as base
import collect_session_reference as session_reference


CASES = ((4, 3), (4, 4), (7, 3), (7, 4))
DURATIONS = (0, 5, 15)
OPEN_COMMAND = -1.0


class Dropout:
    def __init__(self, duration):
        if duration not in DURATIONS:
            raise ValueError('Only the predeclared 0/5/15-step conditions are supported')
        self.duration = duration
        self.trigger_step = None

    def apply(self, requested, step, np):
        requested = np.asarray(requested, dtype=float)
        if requested.shape != (7,) or not np.isfinite(requested).all():
            raise ValueError('Invalid requested action')
        if self.trigger_step is None and requested[-1] > 0.5:
            self.trigger_step = step
        active = bool(self.trigger_step is not None and self.duration > 0
                      and self.trigger_step <= step < self.trigger_step + self.duration)
        applied = requested.copy()
        if active:
            applied[-1] = OPEN_COMMAND
        if not np.array_equal(requested[:6], applied[:6]):
            raise RuntimeError('Fault injector changed a pose command')
        return applied, active

    def state(self, next_action_step):
        return {'duration_steps': self.duration, 'trigger_step': self.trigger_step,
                'next_action_step': next_action_step, 'open_command': OPEN_COMMAND,
                'fault_scope': 'external actuation fault; unavailable as a runtime monitor feature'}

    def checkpoint_steps(self):
        if self.trigger_step is None:
            return set()
        first = (self.trigger_step // 5 + 1) * 5
        end = ((self.trigger_step + self.duration + 4) // 5) * 5
        return {first, max(first, end), max(first, end) + 10}


def first_close(actions, np):
    values = np.asarray(actions)
    if values.ndim != 2 or values.shape[1] != 7 or not np.isfinite(values).all():
        raise ValueError('Invalid reference actions')
    found = np.flatnonzero(values[:, -1] > 0.5)
    return int(found[0]) if len(found) else None


def max_error(left, right, np):
    if left.shape != right.shape:
        return None
    return float(np.max(np.abs(left - right))) if left.size else 0.0


def nominal_match(row, trace, episode, reference, np, atol):
    state_error = max_error(trace['states'], reference['states'], np)
    action_error = max_error(trace['requested_actions'], reference['actions'], np)
    queries_match = row['policy_queries'] == episode['policy_queries']
    matched = bool(state_error is not None and state_error <= atol
                   and action_error is not None and action_error <= 1e-7
                   and np.array_equal(trace['requested_actions'], trace['applied_actions'])
                   and row['success'] == episode['success'] and row['steps'] == episode['steps']
                   and queries_match)
    return {'matched': matched, 'max_state_error': state_error,
            'max_requested_action_error': action_error, 'policy_queries_match': queries_match}


def repeat_match(left, right, np, atol):
    lr, lt = left
    rr, rt = right
    errors = {key: max_error(lt[key], rt[key], np) for key in lt}
    matched = bool(all(value is not None and value <= atol for value in errors.values())
                   and lr['policy_queries'] == rr['policy_queries']
                   and lr['success'] == rr['success'] and lr['steps'] == rr['steps']
                   and lr['trigger_step'] == rr['trigger_step']
                   and lr['overridden_steps'] == rr['overridden_steps'])
    return {'matched': matched, 'maximum_array_errors': errors,
            'policy_queries_match': lr['policy_queries'] == rr['policy_queries']}


def check_reference(episode, reference, np):
    if not episode['completed'] or not episode['success']:
        raise ValueError('This pilot requires a completed successful nominal source')
    if not all(np.isfinite(value).all() for value in reference.values()):
        raise ValueError('Nonfinite reference trace')
    if len(reference['states']) != len(reference['actions']) + 1:
        raise ValueError('Reference state/action lengths differ')
    trigger = first_close(reference['actions'], np)
    if trigger is None or trigger + max(DURATIONS) > 220:
        return None
    widths = np.abs(reference['gripper_positions']).sum(axis=1)
    if trigger + 5 >= len(widths) or not widths[trigger + 5] < widths[trigger] - 1e-4:
        raise ValueError('Reference does not support the expected positive-closes gripper semantics')
    return trigger


def action_mismatch_diagnostics(folder, row, step, wanted, expected, chunk,
                                inputs, expected_query, client, applied_count,
                                audit, np):
    """Measure historical drift and live repeated inference without stepping physics."""
    chunk = np.array(chunk, copy=True)
    error = np.abs(wanted - expected)
    query = row['policy_queries'][-1]
    info = {'step': step, 'query_step': query['step'], 'policy_seed': query['policy_seed'],
            'duration_steps': row['duration_steps'], 'repeat': row['repeat'],
            'maximum_action_error': float(error.max()), 'action_errors': error.tolist(),
            'requested_action': wanted.tolist(), 'reference_action': expected.tolist(),
            'reference_comparison_atol': 1e-7, 'current_chunk_dtype': str(chunk.dtype),
            'reference_action_dtype': str(expected.dtype),
            'query_matches_source': query == expected_query,
            'request_digest_at_diagnostic': base.shared.input_digest(inputs, np),
            'original_query_input_digest': query['input_sha256'],
            'applied_actions_before_mismatch': applied_count,
            'live_repeated_requests': [],
            'scope': 'diagnostic only; no tolerance change and no further physics action'}
    path = folder / 'action_mismatch.json'
    audit.write_json(path, info)
    np.savez_compressed(str(folder / 'action_mismatch.npz'), current_chunk=chunk,
                        requested_action=wanted, reference_action=expected)
    np.savez_compressed(str(folder / 'mismatch_request.npz'),
                        **{key: np.asarray(value) for key, value in inputs.items()})
    for repeat in range(2):
        try:
            repeat_inputs = {key: value.copy() if isinstance(value, np.ndarray) else value
                             for key, value in inputs.items()}
            response = client.infer(repeat_inputs)
            repeated = np.asarray(response['actions'])
            acknowledged = (response.get('misc_seed_protocol') == base.shared.PROTOCOL
                            and response.get('misc_policy_seed') == query['policy_seed'])
            valid = bool(repeated.shape == chunk.shape and np.isfinite(repeated).all())
            difference = max_error(chunk, repeated, np) if valid else None
            info['live_repeated_requests'].append({'repeat': repeat,
                'seed_acknowledged': acknowledged, 'valid_chunk': valid,
                'maximum_difference_from_first_live_chunk': difference})
            np.savez_compressed(str(folder / 'live_repeat_{}.npz'.format(repeat)), actions=repeated)
        except Exception:
            info['live_repeated_requests'].append({'repeat': repeat, 'error': traceback.format_exc()})
        audit.write_json(path, info)
    return info


def execute(args, collection, source, episode, reference, duration, repeat,
            folder, suite, client, audit, ref, spec, mujoco, np, imageio):
    folder.mkdir()
    env = None
    row = {'task_id': episode['task_id'], 'init_state_id': episode['init_state_id'],
           'duration_steps': duration, 'repeat': repeat, 'completed': False,
           'policy_queries': [], 'snapshots': []}
    audit.write_json(folder / 'report.json', row)
    expected_trigger = first_close(reference['actions'], np)
    try:
        np.random.seed(collection['simulator_seed'])
        random.seed(collection['simulator_seed'])
        env, instruction = ref._get_libero_env(suite.get_task(episode['task_id']), 256,
                                              collection['simulator_seed'])
        env.reset()
        initial = suite.get_task_init_states(episode['task_id'])[episode['init_state_id']]
        import hashlib
        if hashlib.sha256(np.ascontiguousarray(initial).tobytes()).hexdigest() != episode['init_state_sha256']:
            raise ValueError('Initial-state assets changed')
        env.set_init_state(initial)
        if float(ref.LIBERO_DUMMY_ACTION[-1]) != OPEN_COMMAND:
            raise ValueError('Reference settling gripper command changed')
        for _ in range(collection['settle_steps']):
            obs, _, done, _ = env.step(ref.LIBERO_DUMMY_ACTION)
            if done:
                raise RuntimeError('Environment ended during settling')
        base.action_bounds(env, np)
        controller = env.robots[0].controller
        if type(controller).__name__ != 'OperationalSpaceController' or float(env.env.control_freq) != 20:
            raise ValueError('Unexpected controller/frequency')
        for key in ('output_min', 'output_max'):
            if not np.array_equal(getattr(controller, key), episode['controller_' + key]):
                raise ValueError('Controller configuration changed')
        gripper = env.robots[0].gripper
        if not callable(getattr(gripper, 'format_action', None)):
            raise ValueError('Unsupported gripper interface')
        # Inspect only: format_action can mutate gripper state and is not called here.
        (folder / 'gripper_source.txt').write_text(inspect.getsource(type(gripper)) + '\n' +
            inspect.getsource(gripper.format_action), encoding='utf-8')
        model, data = audit.native_handles(env, mujoco)
        if audit.model_fingerprint(model) != episode['model_fingerprint']:
            raise ValueError('Model fingerprint changed')
        goals = base.collector.geometry.simple_on_goals(env.env)
        _, hashes = base.collector.geometry.source_record(env.env)
        if hashes != episode['goal_implementation_sha256']:
            raise ValueError('Goal implementation changed')
        states, requested, applied, positions, quats, fingers, flags = [], [], [], [], [], [], []
        frames = {'agentview': [], 'wrist': []}
        snapshots = {}
        queue = collections.deque()
        fault = Dropout(duration)
        success = bool(env.check_success())
        stop = 'already_successful' if success else 'deadline'
        expected_queries = {q['step']: q for q in episode['policy_queries']}
        prefix_max_error = 0.0
        with (folder / 'offline_audit.jsonl').open('w', encoding='utf-8') as offline:
            for step in range(221):
                states.append(np.array(env.get_sim_state(), copy=True))
                positions.append(np.array(obs['robot0_eef_pos'], copy=True))
                quats.append(np.array(obs['robot0_eef_quat'], copy=True))
                fingers.append(np.array(obs['robot0_gripper_qpos'], copy=True))
                if not all(np.isfinite(v).all() for v in (states[-1], positions[-1], quats[-1], fingers[-1])):
                    raise RuntimeError('Nonfinite rollout state')
                for camera, key in (('agentview', 'agentview_image'), ('wrist', 'robot0_eye_in_hand_image')):
                    frames[camera].append(np.ascontiguousarray(obs[key][::-1, ::-1]))
                offline.write(json.dumps(base.collector.offline_labels(
                    env, goals, model, data, mujoco, np, step),
                    default=audit.json_default, allow_nan=False) + '\n')
                if step <= expected_trigger:
                    error = max_error(states[-1], reference['states'][step], np)
                    if error is None or error > source['atol']:
                        raise RuntimeError('Pre-fault state differs from saved nominal source')
                    prefix_max_error = max(prefix_max_error, error)
                if (not queue and step in fault.checkpoint_steps() and not success
                        and stop != 'environment_done' and step < 220):
                    saved = audit.capture(env, spec, mujoco, np)
                    saved.update({'source_observation_sha256': base.shared.observation_digest(obs, np),
                                  'policy_queue': [], 'fault_runtime': fault.state(step),
                                  'request_seed_schedule': 'misc-independent-trunks-v1',
                                  'stress_snapshot_version': 1})
                    snapshots[step] = saved
                    for camera in frames:
                        imageio.imwrite(str(folder / '{}_step_{:03d}.png'.format(camera, step)), frames[camera][-1])
                if success or stop == 'environment_done' or step == 220:
                    break
                if not queue:
                    seed = base.collector.request_seed(episode['task_id'], episode['init_state_id'], step)
                    inputs = base.shared.request(obs, instruction, seed, ref, np)
                    query = {'step': step, 'policy_seed': seed,
                             'input_sha256': base.shared.input_digest(inputs, np)}
                    if step <= expected_trigger and query != expected_queries.get(step):
                        raise RuntimeError('Pre-fault policy input/seed differs from nominal')
                    result = client.infer(inputs)
                    if (result.get('misc_seed_protocol') != base.shared.PROTOCOL
                            or result.get('misc_policy_seed') != seed):
                        raise RuntimeError('Server did not acknowledge the policy request key')
                    chunk = np.asarray(result['actions'])
                    if chunk.ndim != 2 or chunk.shape[0] < 5 or chunk.shape[1] != 7 or not np.isfinite(chunk).all():
                        raise RuntimeError('Invalid policy action chunk')
                    row['policy_queries'].append(query)
                    queue.extend(chunk[:5].copy())
                wanted = np.array(queue.popleft(), copy=True)
                if step <= expected_trigger and not np.allclose(wanted, reference['actions'][step], rtol=0, atol=1e-7):
                    diagnostic = action_mismatch_diagnostics(folder, row, step, wanted,
                        reference['actions'][step], chunk, inputs,
                        expected_queries.get(row['policy_queries'][-1]['step']),
                        client, len(applied), audit, np)
                    row['action_mismatch'] = diagnostic
                    print('ACTION MISMATCH DIAGNOSTIC:\n' + json.dumps(diagnostic, indent=2), flush=True)
                    raise RuntimeError('Pre-fault policy action differs from nominal at step {} '
                        '(max error {:.9g}); see {}'.format(step,
                        diagnostic['maximum_action_error'], folder / 'action_mismatch.json'))
                actual, active = fault.apply(wanted, step, np)
                if fault.trigger_step is not None and fault.trigger_step != expected_trigger:
                    raise RuntimeError('Close-event timing differs from nominal source')
                obs, _, done, _ = env.step(actual.tolist())
                requested.append(wanted); applied.append(actual); flags.append(active)
                success = bool(env.check_success())
                if success:
                    stop = 'benchmark_success'
                elif done:
                    stop = 'environment_done'
        trace = {'states': np.stack(states), 'requested_actions': np.asarray(requested).reshape((-1, 7)),
                 'applied_actions': np.asarray(applied).reshape((-1, 7)), 'eef_positions': np.stack(positions),
                 'eef_quaternions': np.stack(quats), 'gripper_positions': np.stack(fingers),
                 'fault_active': np.asarray(flags, dtype=np.uint8)}
        row.update({'success': success, 'steps': len(applied), 'stop_reason': stop,
                    'trigger_step': fault.trigger_step, 'overridden_steps': int(sum(flags)),
                    'fault_window_complete': bool(fault.trigger_step is not None and len(applied) >= fault.trigger_step + duration),
                    'pretrigger_max_state_error': prefix_max_error, 'snapshots': sorted(snapshots)})
        np.savez_compressed(str(folder / 'trace.npz'), **trace)
        with (folder / 'selected_snapshots.pkl').open('wb') as handle:
            pickle.dump(snapshots, handle, protocol=4)
        for camera, values in frames.items():
            imageio.mimwrite(str(folder / (camera + '.mp4')), values, fps=20)
        # Fixed replay uses the actions actually applied, including the fault.
        # Future adaptive branches must separately restore fault_runtime.
        row['replay_controls'] = []
        for step, snapshot in sorted(snapshots.items()):
            restored = base.shared.restored_observation(env, snapshot, audit, spec, mujoco, np)
            if base.shared.observation_digest(restored, np) != snapshot['source_observation_sha256']:
                raise RuntimeError('Stress checkpoint observation restore differs')
            control = audit.replay(env, snapshot, base.shared.RESTORE,
                trace['applied_actions'][step:], trace['states'][step:], success,
                spec, mujoco, np, source['atol'], folder / 'replay_{:03d}.npz'.format(step))
            row['replay_controls'].append(dict(control, step=step))
            if not control['matched_within_tolerance']:
                raise RuntimeError('Stress fixed-action replay failed')
        if duration == 0:
            row['nominal_control'] = nominal_match(row, trace, episode, reference, np, source['atol'])
            if not row['nominal_control']['matched']:
                raise RuntimeError('Clean sham did not reproduce nominal; stop before fault comparison')
        row['completed'] = True
        return row, trace
    except Exception:
        row['error'] = traceback.format_exc()
        raise
    finally:
        try:
            if env is not None:
                env.close()
        finally:
            audit.write_json(folder / 'report.json', row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--repo', type=Path, default=Path.home() / 'misc/openpi')
    parser.add_argument('--audit-module', type=Path, default=Path(__file__).with_name('checkpoint_audit_v2.py'))
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=18765)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--diagnostic-only', action='store_true',
                        help='One clean source case only; no fault injection; save inference mismatch diagnostics')
    args = parser.parse_args()
    collection, source = base.validate_collection(args)
    code_dir = Path(__file__).resolve().parent
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=str(code_dir), check=True,
                            capture_output=True, text=True).stdout.strip()
    if subprocess.run(['git', 'status', '--porcelain'], cwd=str(code_dir), check=True,
                       capture_output=True, text=True).stdout.strip():
        raise ValueError('Commit code before running this pilot')
    session_control = None
    if not args.diagnostic_only or (args.run / 'reference_lineage.json').is_file():
        session_control = session_reference.validate_session_reference(args.run, args.port)
    for key, value in (('LIBERO_CONFIG_PATH', str(Path.home() / 'misc/libero-config')),
                       ('MUJOCO_GL', 'egl'), ('PYOPENGL_PLATFORM', 'egl')):
        os.environ.setdefault(key, value)
    sys.path.insert(0, str(args.repo / 'third_party/libero'))
    import imageio
    import mujoco
    import numpy as np
    import robosuite
    from libero.libero import benchmark
    from openpi_client.websocket_client_policy import WebsocketClientPolicy
    if mujoco.__version__ != collection['mujoco'] or robosuite.__version__ != collection['robosuite']:
        raise ValueError('Simulator versions changed')
    audit = base.provenance.load_helper(args.audit_module)
    ref, evaluator_hash = audit.load_reference(args.repo)
    if evaluator_hash != source['upstream_evaluator_sha256']:
        raise ValueError('Upstream evaluator changed')
    client = WebsocketClientPolicy(host=args.host, port=args.port)
    metadata = client.get_server_metadata()
    for key in ('misc_seed_protocol', 'misc_config', 'misc_checkpoint',
                'misc_policy_source_sha256', 'misc_adapter_sha256'):
        if key not in metadata or metadata[key] != collection['server_metadata'].get(key):
            raise ValueError('Policy server differs from nominal source: ' + key)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    output = (args.output or Path.home() / 'misc/runs' / ('gripper_dropout_' + timestamp)).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    cases = CASES[:1] if args.diagnostic_only else CASES
    durations = (0,) if args.diagnostic_only else DURATIONS
    repetitions = 1 if args.diagnostic_only else 2
    report = {'gripper_dropout_version': 3, 'completed': False, 'git_commit': commit, 'git_dirty': False,
              'host': platform.node(), 'python': sys.version, 'script_sha256': base.sha(__file__),
              'source_run': str(args.run), 'source_report_sha256': base.sha(args.run / 'report.json'),
              'helper_sha256': {Path(p).name: base.sha(p) for p in
                                (base.__file__, base.collector.__file__, base.shared.__file__,
                                 args.audit_module, session_reference.__file__)},
              'session_control': session_control,
              'server_metadata': metadata, 'cases': cases, 'durations_steps': durations,
              'diagnostic_only': args.diagnostic_only,
              'repetitions': repetitions, 'deadline_steps': 220, 'rows': [], 'duplicate_controls': [], 'ineligible': [],
              'limitations': ['controlled execution fault; not natural failure prevalence',
                              'two identical repeats check determinism, not independent efficacy',
                              'no monitor training or recovery response evaluated',
                              'old pilot harness is incompatible; adaptive branches must restore fault schedule and queue',
                              'raw camera arrays not retained; videos are development review artifacts']}
    audit.write_json(output / 'report.json', report)
    print('Output: {}'.format(output), flush=True)
    try:
        suite = benchmark.get_benchmark_dict()[collection['suite']]()
        spec = int(mujoco.mjtState.mjSTATE_INTEGRATION)
        for task, init in cases:
            episode = next(e for e in collection['episodes'] if e['task_id'] == task and e['init_state_id'] == init)
            src = args.run / 'task_{:02d}_init_{:03d}'.format(task, init)
            with np.load(str(src / 'nominal_trace.npz'), allow_pickle=False) as saved:
                reference = {key: saved[key].copy() for key in saved.files}
            if check_reference(episode, reference, np) is None:
                report['ineligible'].append({'task_id': task, 'init_state_id': init, 'reason': 'no eligible close event'})
                continue
            case_dir = output / src.name
            case_dir.mkdir()
            for duration in durations:
                first = None
                for repeat in range(repetitions):
                    if session_control is not None:
                        session_reference.validate_session_reference(args.run, args.port)
                    folder = case_dir / 'drop_{:02d}_repeat_{}'.format(duration, repeat)
                    result = execute(args, collection, source, episode, reference, duration, repeat,
                                     folder, suite, client, audit, ref, spec, mujoco, np, imageio)
                    if session_control is not None:
                        session_reference.validate_session_reference(args.run, args.port)
                    row, trace = result
                    report['rows'].append(row)
                    if first is None:
                        first = result
                    else:
                        control = repeat_match(first, result, np, source['atol'])
                        report['duplicate_controls'].append(dict(control, task_id=task, init_state_id=init,
                                                                  duration_steps=duration))
                        if not control['matched']:
                            raise RuntimeError('Duplicate stress rollout differs; stop')
                    audit.write_json(output / 'report.json', report)
                    print('task={} init={} dropout={} repeat={} success={} steps={} trigger={} overridden={} replay={}/{}'.format(
                        task, init, duration, repeat, row['success'], row['steps'], row['trigger_step'],
                        row['overridden_steps'], len(row['replay_controls']), len(row['snapshots'])), flush=True)
        report['completed'] = True
        report['all_duplicate_controls_match'] = (all(c['matched'] for c in report['duplicate_controls'])
                                                if report['duplicate_controls'] else None)
        report['first_repeat_outcomes'] = {str(duration): {
            'cases': sum(r['duration_steps'] == duration and r['repeat'] == 0 for r in report['rows']),
            'successes': sum(r['duration_steps'] == duration and r['repeat'] == 0 and r['success'] for r in report['rows'])}
            for duration in durations}
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    finally:
        audit.write_json(output / 'report.json', report)
    print(json.dumps(report['first_repeat_outcomes'], indent=2), flush=True)
    if args.diagnostic_only:
        print('CLEAN DIAGNOSTIC COMPLETE. No fault injected; inspect historical reproduction control.', flush=True)
    else:
        print('STRESS PILOT COMPLETE. Inspect errors, self-recovery and controls; no recovery efficacy claim.', flush=True)
    print('Report: {}'.format(output / 'report.json'), flush=True)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Inspect geometric goal predicates in this project's recorded LIBERO pilot.

No policy server, training, new action execution or source-file edits. Rebuilds
the source environment and queries recorded qpos/qvel/time states. This is a
geometry diagnostic, not a complete-state restore/replay audit. Only simple
`on` goals are accepted. Use only your own v2 audit snapshots (trusted pickle).
"""

import argparse
from datetime import datetime, timezone
import hashlib
import inspect
import json
import os
from pathlib import Path
import pickle
import sys
import traceback

import checkpoint_portability_audit as provenance


def parse_cases(requested, report):
    available = {(int(r['task_id']), int(r['checkpoint_step']), int(r['repeat']))
                 for r in report['rows']}
    cases = []
    for item in requested:
        case = tuple(int(value) for value in item.split(':'))
        if len(case) != 3 or case not in available or case in cases:
            raise ValueError('Use distinct recorded task:checkpoint:repeat cases')
        cases.append(case)
    return cases


def offsets(length):
    return sorted({min(value, length) for value in (0, 5, 20, 40, 60, 80, 85, 86, 90, length)})


def simple_on_goals(core):
    goals = core.parsed_problem['goal_state']
    if not goals or any(len(goal) != 3 or str(goal[0]).lower() != 'on' for goal in goals):
        raise ValueError('This geometry diagnostic supports only simple binary on goals')
    return goals


def named_positions(core, native_model, native_data, names, mujoco):
    positions = {}
    for name in sorted(names):
        body_id = getattr(core, 'obj_body_id', {}).get(name)
        if body_id is None:
            obj = getattr(core, 'objects_dict', {}).get(name)
            root = getattr(obj, 'root_body', None)
            if root is not None:
                body_id = mujoco.mj_name2id(native_model, mujoco.mjtObj.mjOBJ_BODY, root)
        if body_id is None or int(body_id) < 0:
            raise RuntimeError('Cannot identify named goal-object body: {}'.format(name))
        positions[name] = {'body_id': int(body_id),
                           'position_m': native_data.xpos[int(body_id)].copy().tolist(),
                           'quaternion_wxyz': native_data.xquat[int(body_id)].copy().tolist()}
    return positions


def goal_contacts(native_model, native_data, goal_names, mujoco):
    selected = []
    for index in range(native_data.ncon):
        contact = native_data.contact[index]
        names = [mujoco.mj_id2name(native_model, mujoco.mjtObj.mjOBJ_GEOM, int(geom))
                 or 'unnamed' for geom in (contact.geom1, contact.geom2)]
        if any(any(geom.startswith(obj) for obj in goal_names) for geom in names):
            selected.append({'geoms': names, 'distance_m': float(contact.dist)})
    return selected


def geometry_record(env, state, audit, goals, mujoco, np):
    observation = env.set_init_state(state.copy())
    readback_error = float(np.max(np.abs(env.get_sim_state() - state)))
    if readback_error > 1e-8:
        raise RuntimeError('Recorded geometric state did not restore: {}'.format(readback_error))
    model, data = audit.native_handles(env, mujoco)
    names = {str(name) for goal in goals for name in goal[1:]}
    positions = named_positions(env.env, model, data, names, mujoco)
    predicates = []
    for goal in goals:
        delta = (np.asarray(positions[goal[1]]['position_m'])
                 - np.asarray(positions[goal[2]]['position_m']))
        predicates.append({'goal': list(goal), 'satisfied': bool(env.env._eval_predicate(goal)),
                           'body_center_delta_m': delta.tolist(),
                           'body_center_xy_distance_m': float(np.linalg.norm(delta[:2]))})
    record = {'state_readback_max_error': readback_error,
              'success': bool(env.check_success()), 'predicates': predicates,
              'goal_object_poses': positions,
              'goal_contacts': goal_contacts(model, data, names, mujoco)}
    return record, observation


def source_record(core):
    pieces = []
    hashes = {}
    for name in ('_check_success', '_eval_predicate'):
        method = getattr(core, name)
        pieces.append('\n### {}\n{}'.format(name, inspect.getsource(method)))
        path = Path(inspect.getfile(method))
        hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    # Store installed implementations, rather than assuming online main matches.
    from libero.libero.envs import predicates
    pieces.append('\n### Predicate dispatch module\n' + inspect.getsource(predicates))
    path = Path(inspect.getfile(predicates))
    hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    for key, value in vars(predicates).items():
        if inspect.isclass(value) and key.lower() == 'on':
            pieces.append('\n### On predicate\n' + inspect.getsource(value))
            path = Path(inspect.getfile(value))
            hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    # On often delegates to an object's check_ontop method. Include those
    # installed modules too, so the actual geometric/contact conditions survive.
    for goal in simple_on_goals(core):
        for name in goal[1:]:
            state_object = core.object_states_dict[name]
            for cls in type(state_object).__mro__:
                if cls is object:
                    continue
                module = inspect.getmodule(cls)
                path = Path(inspect.getfile(module))
                if str(path) not in hashes:
                    pieces.append('\n### Object-state implementation: {}\n{}'.format(
                        module.__name__, inspect.getsource(module)))
                    hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return '\n'.join(pieces), hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', type=Path, required=True)
    parser.add_argument('--source-run', type=Path)
    parser.add_argument('--repo', type=Path, default=Path.home() / 'misc/openpi')
    parser.add_argument('--audit-module', type=Path,
                        default=Path(__file__).with_name('checkpoint_audit_v2.py'))
    parser.add_argument('--cases', nargs='+', default=['4:45:1', '4:75:1', '7:35:0'])
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    args.pilot = args.pilot.expanduser().resolve()
    pilot = json.loads((args.pilot / 'report.json').read_text())
    if not pilot.get('completed') or pilot.get('pilot_version') != 1:
        raise ValueError('Use the completed original recovery pilot')
    args.run = args.source_run or Path(pilot['source_run'])
    source = provenance.validate_source(args)
    cases = parse_cases(args.cases, pilot)
    os.environ.setdefault('LIBERO_CONFIG_PATH', str(Path.home() / 'misc/libero-config'))
    os.environ.setdefault('MUJOCO_GL', 'egl')
    os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')
    sys.path.insert(0, str(args.repo / 'third_party/libero'))
    import imageio
    import mujoco
    import numpy as np
    import robosuite
    from libero.libero import benchmark

    if mujoco.__version__ != source['mujoco'] or robosuite.__version__ != source['robosuite']:
        raise ValueError('Simulator versions differ from source run')
    audit = provenance.load_helper(args.audit_module)
    reference, ref_hash = audit.load_reference(args.repo)
    if ref_hash != source['upstream_evaluator_sha256']:
        raise ValueError('Upstream evaluator changed')
    output = (args.output or Path.home() / 'misc/runs' /
              ('goal_inspection_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ'))).expanduser()
    output.mkdir(parents=True, exist_ok=False)
    report = {'goal_diagnostic_version': 1, 'pilot_run': str(args.pilot),
              'source_run': str(args.run), 'cases': cases,
              'scope': 'recorded geometric states queried without stepping physics',
              'not_tested': ['complete-state replay', 'physical cause', 'new policy actions',
                             'five-status labels', 'new recovery effectiveness'],
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'tasks': []}
    audit.write_json(output / 'report.json', report)
    print('Output: {}'.format(output), flush=True)
    suite = benchmark.get_benchmark_dict()[source['suite']]()
    for task_id, checkpoint, repeat in cases:
        env = None
        case_report = {'task_id': task_id, 'checkpoint_step': checkpoint, 'repeat': repeat, 'branches': []}
        report['tasks'].append(case_report)
        try:
            np.random.seed(source['seed'])
            task = suite.get_task(task_id)
            env, instruction = reference._get_libero_env(task, 256, source['seed'])
            case_report['instruction'] = instruction
            env.reset()
            env.set_init_state(suite.get_task_init_states(task_id)[source['init_state_id']])
            # Only our own previously generated v2 snapshot file is loaded.
            with (args.run / 'task_{:02d}'.format(task_id) / 'selected_snapshots.pkl').open('rb') as handle:
                snapshot = pickle.load(handle)[checkpoint]
            model, _ = audit.native_handles(env, mujoco)
            if audit.model_fingerprint(model) != snapshot['model_fingerprint']:
                raise ValueError('Environment model fingerprint differs from the original checkpoint')
            goals = simple_on_goals(env.env)
            case_report['goal_states'] = goals
            source_text, hashes = source_record(env.env)
            case_report['implementation_sha256'] = hashes
            case_dir = output / 'task_{:02d}_step_{:03d}_repeat_{}'.format(task_id, checkpoint, repeat)
            case_dir.mkdir()
            (case_dir / 'installed_goal_source.txt').write_text(source_text, encoding='utf-8')
            for arm in ('continue', 'hold', 'retract'):
                saved = next(row for row in pilot['rows'] if
                             (row['task_id'], row['checkpoint_step'], row['repeat'], row['arm'])
                             == (task_id, checkpoint, repeat, arm))
                trace_path = args.pilot / 'task_{:02d}_step_{:03d}'.format(task_id, checkpoint) / (
                    '{}_repeat_{}.npz'.format(arm, repeat))
                with np.load(str(trace_path), allow_pickle=False) as trace:
                    states = trace['states'].copy()
                if (states.ndim != 2 or len(states) != saved['steps'] + 1
                        or not np.isfinite(states).all()):
                    raise ValueError('Pilot trace has invalid shape, length or nonfinite values')
                if not np.array_equal(states[0], snapshot['legacy']):
                    raise ValueError('Pilot initial state differs from the original checkpoint')
                branch = {'arm': arm, 'saved_success': saved['success'], 'samples': []}
                case_report['branches'].append(branch)
                final_observation = None
                for offset in offsets(len(states) - 1):
                    item, observation = geometry_record(env, states[offset], audit, goals, mujoco, np)
                    item['offset'] = offset
                    branch['samples'].append(item)
                    final_observation = observation
                final = branch['samples'][-1]
                branch['final_success_agrees'] = final['success'] == saved['success']
                for camera in ('agentview_image', 'robot0_eye_in_hand_image'):
                    imageio.imwrite(str(case_dir / '{}_final_{}.png'.format(arm, camera)),
                                    np.ascontiguousarray(final_observation[camera][::-1, ::-1]))
                print('task={} checkpoint={} repeat={} arm={} saved={} geometry={} agrees={}'.format(
                    task_id, checkpoint, repeat, arm, saved['success'], final['success'],
                    branch['final_success_agrees']), flush=True)
                print('  final predicates: {}'.format(final['predicates']), flush=True)
                audit.write_json(output / 'report.json', report)
        except Exception:
            case_report['error'] = traceback.format_exc()
            print(case_report['error'], flush=True)
        finally:
            if env is not None:
                try:
                    env.close()
                except Exception:
                    case_report['cleanup_error'] = traceback.format_exc()
            audit.write_json(output / 'report.json', report)
    rows = [branch for case in report['tasks'] for branch in case['branches']]
    complete = len(rows) == len(cases) * 3 and all(
        not case.get('error') and not case.get('cleanup_error') for case in report['tasks'])
    agrees = complete and all(row.get('final_success_agrees', False) for row in rows)
    report['all_final_success_labels_agree'] = bool(agrees)
    report['completed'] = bool(complete)
    audit.write_json(output / 'report.json', report)
    print('Geometry inspection complete={} all_final_labels_agree={}'.format(complete, agrees), flush=True)
    print('Report: {}'.format(output / 'report.json'), flush=True)
    return 0 if agrees else 1


if __name__ == '__main__':
    sys.exit(main())

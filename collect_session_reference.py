#!/usr/bin/env python3
"""Create an explicit fresh nominal reference after measured historical drift.

Runs the unchanged collector on the same four predeclared source cases. Keeps
the historical run intact and records lineage plus the live server process.
This does not diagnose why historical inference differs, relax tolerances,
or certify full policy-trajectory repeatability. --screen-after optionally
launches the existing fault screen immediately after successful collection.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import platform
from pathlib import Path
import re
import subprocess
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_evidence(history_path, diagnostic_path):
    history = json.loads((history_path / 'report.json').read_text())
    diagnostic = json.loads((diagnostic_path / 'report.json').read_text())
    evidence_path = diagnostic_path / 'task_04_init_003/drop_00_repeat_0/action_mismatch.json'
    evidence = json.loads(evidence_path.read_text())
    if (not history.get('completed') or history.get('independent_trunks_version') != 1
            or diagnostic.get('source_report_sha256') != sha(history_path / 'report.json')
            or not diagnostic.get('diagnostic_only') or evidence.get('duration_steps') != 0
            or not evidence.get('query_matches_source')
            or evidence.get('request_digest_at_diagnostic') != evidence.get('original_query_input_digest')
            or not evidence['maximum_action_error'] > evidence['reference_comparison_atol']):
        raise ValueError('Expected measured historical output drift for the same input and seed')
    repeats = evidence.get('live_repeated_requests', [])
    if len(repeats) < 2 or not all(r.get('seed_acknowledged') and r.get('valid_chunk')
            and r.get('maximum_difference_from_first_live_chunk') == 0.0 for r in repeats):
        raise ValueError('Repeated live inference was not identical; investigate that before refreshing reference')
    return history, evidence, evidence_path


def server_identity(port):
    result = subprocess.run(['ss', '-H', '-ltnp', 'sport = :{}'.format(port)],
                            check=True, capture_output=True, text=True)
    pids = set(re.findall(r'pid=(\d+)', result.stdout))
    if len(pids) != 1:
        raise ValueError('Expected one identifiable current policy listener; keep the existing server running')
    pid = next(iter(pids))
    # Process start time disambiguates PID reuse. The remaining stat fields
    # begin at field 3 after the final ')' in the process command name.
    fields = Path('/proc/{}/stat'.format(pid)).read_text().rsplit(')', 1)[1].split()
    return {'pid': int(pid), 'start_ticks': fields[19],
            'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip()}


def validate_session_reference(collection, port):
    """Reject a stale server/reference before running any simulator condition."""
    collection = Path(collection).resolve()
    lineage_path = collection / 'reference_lineage.json'
    if not lineage_path.is_file():
        raise ValueError('Full fault screen requires an explicit session reference; collect one first')
    context = json.loads(lineage_path.read_text())
    expected = context.get('policy_server_before')
    if (context.get('reference_refresh_version') != 1 or not context.get('completed')
            or Path(context.get('collection', '')).resolve() != collection
            or context.get('collection_report_sha256') != sha(collection / 'report.json')
            or not isinstance(expected, dict)
            or set(expected) != {'pid', 'start_ticks', 'boot_id'}
            or context.get('policy_server_after') != expected):
        raise ValueError('Session-reference lineage is incomplete or does not match this collection')
    current = server_identity(port)
    if current != expected:
        raise RuntimeError('Policy server changed since reference collection; stop this comparison. '
                           'Collect a new reference and keep that server running for the screen')
    return {'process_identity': current, 'reference_lineage_sha256': sha(lineage_path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history-run', type=Path, required=True)
    parser.add_argument('--diagnostic-run', type=Path, required=True)
    parser.add_argument('--repo', type=Path, default=Path.home() / 'misc/openpi')
    parser.add_argument('--port', type=int, default=18765)
    parser.add_argument('--screen-after', action='store_true',
                        help='After four successful nominal cases, immediately launch the unchanged fault design')
    args = parser.parse_args()
    args.history_run = args.history_run.expanduser().resolve()
    args.diagnostic_run = args.diagnostic_run.expanduser().resolve()
    history, evidence, evidence_path = validate_evidence(args.history_run, args.diagnostic_run)
    code = Path(__file__).resolve().parent
    collector = code / 'collect_independent_trunks.py'
    if sha(collector) != history['script_sha256']:
        raise ValueError('Do not change the pinned collector while creating this reference')
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=str(code),
                            check=True, capture_output=True, text=True).stdout.strip()
    if subprocess.run(['git', 'status', '--porcelain'], cwd=str(code),
                       check=True, capture_output=True, text=True).stdout.strip():
        raise ValueError('Commit the code before collecting a new reference')
    identity = server_identity(args.port)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    container = Path.home() / 'misc/runs' / ('session_reference_' + timestamp)
    container.mkdir(parents=True, exist_ok=False)
    collection = container / 'collection'
    context = {'reference_refresh_version': 1, 'completed': False,
               'execution_host': platform.node(), 'git_commit': commit, 'script_sha256': sha(__file__),
               'collector_sha256': sha(collector), 'historical_run': str(args.history_run),
               'historical_report_sha256': sha(args.history_run / 'report.json'),
               'diagnostic_run': str(args.diagnostic_run), 'diagnostic_evidence_sha256': sha(evidence_path),
               'historical_action_error': evidence['maximum_action_error'],
               'live_repeat_maximum_errors': [r['maximum_difference_from_first_live_chunk']
                                            for r in evidence['live_repeated_requests']],
               'policy_server_before': identity, 'collection': str(collection),
               'screen_after_requested': args.screen_after,
               'cases': [[4, 3], [4, 4], [7, 3], [7, 4]],
               'reason': 'Explicit new runtime reference after historical action mismatch; old data preserved',
               'limitations': ['backend/model cause of historical drift remains unresolved',
                               'same process identity is not a weights fingerprint',
                               'full trajectory policy repeats still require clean sham checks',
                               'reference collection injects no faults; optional subsequent screen is recorded separately']}
    path = container / 'reference_context.json'
    path.write_text(json.dumps(context, indent=2) + '\n')
    print('Reference context: {}'.format(path), flush=True)
    command = [sys.executable, '-u', str(collector), '--source-run', history['source_run'],
               '--repo', str(args.repo.expanduser()), '--init-state-ids', '3', '4',
               '--port', str(args.port), '--output', str(collection)]
    try:
        process = subprocess.run(command, check=False)
        context['collector_return_code'] = process.returncode
        context['policy_server_after'] = server_identity(args.port)
        if process.returncode:
            raise RuntimeError('Fresh collection failed; preserve its logs and partial output')
        if context['policy_server_after'] != identity:
            raise RuntimeError('Policy server process changed during reference collection')
        result = json.loads((collection / 'report.json').read_text())
        actual = sorted((e['task_id'], e['init_state_id']) for e in result['episodes'])
        if actual != [(4, 3), (4, 4), (7, 3), (7, 4)] or not result['completed'] or not result['all_available_replay_controls_match']:
            raise RuntimeError('Fresh collection coverage or replay checks failed')
        context['collection_report_sha256'] = sha(collection / 'report.json')
        context['nominal_successes'] = sum(e['success'] for e in result['episodes'])
        context['all_nominal_sources_successful'] = all(e['success'] for e in result['episodes'])
        context['completed'] = True
    except Exception as error:
        context['error'] = '{}: {}'.format(type(error).__name__, error)
        raise
    finally:
        path.write_text(json.dumps(context, indent=2) + '\n')
        if collection.exists():
            (collection / 'reference_lineage.json').write_text(json.dumps(context, indent=2) + '\n')
    print('FRESH REFERENCE COMPLETE: {}'.format(collection), flush=True)
    print('Nominal successes: {}/4. Review before any fault pilot; keep this server running.'.format(
        context['nominal_successes']), flush=True)
    if args.screen_after:
        if not context['all_nominal_sources_successful']:
            raise RuntimeError('New nominal failures retained; no fault screen launched. Review all outcomes')
        validate_session_reference(collection, args.port)
        print('Launching predeclared screen against this session reference; clean controls remain mandatory.', flush=True)
        subprocess.run([sys.executable, '-u', str(code / 'screen_gripper_dropout.py'),
                        '--run', str(collection), '--repo', str(args.repo.expanduser()),
                        '--port', str(args.port)], check=True)


if __name__ == '__main__':
    main()

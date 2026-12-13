"""Reference lineage, evidence gates and preservation of new nominal failures."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collect_session_reference as refresh


class SessionReferenceTests(unittest.TestCase):
    def evidence(self, root):
        history, diagnostic = root / 'history', root / 'diagnostic'
        history.mkdir(); diagnostic.mkdir()
        collector = Path(refresh.__file__).with_name('collect_independent_trunks.py')
        source = {'completed': True, 'independent_trunks_version': 1,
                  'script_sha256': refresh.sha(collector), 'source_run': '/original/audit_v2'}
        (history / 'report.json').write_text(json.dumps(source))
        (diagnostic / 'report.json').write_text(json.dumps({
            'source_report_sha256': refresh.sha(history / 'report.json'), 'diagnostic_only': True}))
        path = diagnostic / 'task_04_init_003/drop_00_repeat_0/action_mismatch.json'
        path.parent.mkdir(parents=True)
        values = {'duration_steps': 0, 'query_matches_source': True,
                  'request_digest_at_diagnostic': 'same', 'original_query_input_digest': 'same',
                  'maximum_action_error': .000976, 'reference_comparison_atol': 1e-7,
                  'live_repeated_requests': [dict(seed_acknowledged=True, valid_chunk=True,
                      maximum_difference_from_first_live_chunk=0.) for _ in range(2)]}
        path.write_text(json.dumps(values))
        return history, diagnostic, path, values

    def test_evidence_requires_stable_live_repeats(self):
        with tempfile.TemporaryDirectory() as temporary:
            h, d, p, values = self.evidence(Path(temporary))
            refresh.validate_evidence(h, d)
            values['live_repeated_requests'][0]['maximum_difference_from_first_live_chunk'] = .01
            p.write_text(json.dumps(values))
            with self.assertRaises(ValueError):
                refresh.validate_evidence(h, d)

    def test_changed_input_or_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            h, d, p, values = self.evidence(Path(temporary))
            values['request_digest_at_diagnostic'] = 'different'
            p.write_text(json.dumps(values))
            with self.assertRaises(ValueError):
                refresh.validate_evidence(h, d)
            values['request_digest_at_diagnostic'] = 'same'
            p.write_text(json.dumps(values))
            (h / 'report.json').write_text('{}')
            with self.assertRaises(ValueError):
                refresh.validate_evidence(h, d)

    def test_server_identity_includes_start_time(self):
        stat = '999 (python worker) ' + ' '.join(['S'] + ['0'] * 18 + ['12345'] + ['0'] * 5)
        def read(path, *args, **kwargs):
            return stat if path.name == 'stat' else 'boot-id\n'
        with mock.patch.object(refresh.subprocess, 'run', return_value=SimpleNamespace(stdout='LISTEN users:(("python",pid=999,fd=3))')), \
                mock.patch.object(Path, 'read_text', autospec=True, side_effect=read):
            self.assertEqual(refresh.server_identity(18765), {'pid': 999, 'start_ticks': '12345', 'boot_id': 'boot-id'})

    def test_missing_or_multiple_policy_listeners_rejected(self):
        for output in ['', 'pid=1 pid=2']:
            with mock.patch.object(refresh.subprocess, 'run', return_value=SimpleNamespace(stdout=output)):
                with self.assertRaises(ValueError):
                    refresh.server_identity(18765)

    def test_session_guard_rejects_restart_pid_reuse_and_changed_reference(self):
        with tempfile.TemporaryDirectory() as temporary:
            collection = Path(temporary)
            with self.assertRaisesRegex(ValueError, 'explicit session reference'):
                refresh.validate_session_reference(collection, 18765)
            (collection / 'report.json').write_text('{}')
            identity = {'pid': 10, 'start_ticks': '100', 'boot_id': 'boot-1'}
            context = {'reference_refresh_version': 1, 'completed': True,
                       'collection': str(collection.resolve()),
                       'collection_report_sha256': refresh.sha(collection / 'report.json'),
                       'policy_server_before': identity, 'policy_server_after': identity}
            (collection / 'reference_lineage.json').write_text(json.dumps(context))
            with mock.patch.object(refresh, 'server_identity', return_value=identity):
                self.assertEqual(refresh.validate_session_reference(collection, 18765)['process_identity'], identity)
                for key, value in [('pid', 11), ('start_ticks', '101'), ('boot_id', 'boot-2')]:
                    with mock.patch.object(refresh, 'server_identity', return_value=dict(identity, **{key: value})):
                        with self.assertRaisesRegex(RuntimeError, 'server changed'):
                            refresh.validate_session_reference(collection, 18765)
                (collection / 'report.json').write_text('{"changed": true}')
                with self.assertRaisesRegex(ValueError, 'lineage'):
                    refresh.validate_session_reference(collection, 18765)

    def test_full_pilot_rejects_stale_session_before_loading_simulator(self):
        import screen_gripper_dropout as pilot
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            def validate(args):
                args.run = root
                return {}, {}
            arguments = ['screen_gripper_dropout.py', '--run', str(root)]
            with mock.patch.object(sys, 'argv', arguments), \
                    mock.patch.object(pilot.base, 'validate_collection', side_effect=validate), \
                    mock.patch.object(pilot.subprocess, 'run', return_value=SimpleNamespace(stdout='')), \
                    mock.patch.object(pilot.session_reference, 'validate_session_reference',
                                      side_effect=RuntimeError('server changed')) as guard:
                with self.assertRaisesRegex(RuntimeError, 'server changed'):
                    pilot.main()
                guard.assert_called_once_with(root, 18765)

    def test_new_nominal_failure_is_retained_and_old_source_untouched(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            h, d, _, _ = self.evidence(root)
            old = (h / 'report.json').read_bytes()
            commands = []
            def run(command, **kwargs):
                commands.append(command)
                if command[0] == 'git':
                    return SimpleNamespace(stdout='commit\n' if command[1] == 'rev-parse' else '', returncode=0)
                destination = Path(command[command.index('--output') + 1])
                destination.mkdir()
                report = {'completed': True, 'all_available_replay_controls_match': True,
                          'episodes': [{'task_id': task, 'init_state_id': init, 'success': i != 0}
                                       for i, (task, init) in enumerate([(4, 3), (4, 4), (7, 3), (7, 4)])]}
                (destination / 'report.json').write_text(json.dumps(report))
                return SimpleNamespace(returncode=0)
            arguments = ['collect_session_reference.py', '--history-run', str(h), '--diagnostic-run', str(d),
                         '--screen-after']
            with mock.patch.object(sys, 'argv', arguments), mock.patch.object(Path, 'home', return_value=root), \
                    mock.patch.object(refresh, 'server_identity', return_value={'pid': 999, 'start_ticks': '12345'}), \
                    mock.patch.object(refresh.subprocess, 'run', side_effect=run), mock.patch('builtins.print'):
                with self.assertRaisesRegex(RuntimeError, 'nominal failures retained'):
                    refresh.main()
            contexts = list((root / 'misc/runs').glob('session_reference_*/reference_context.json'))
            self.assertEqual(len(contexts), 1)
            context = json.loads(contexts[0].read_text())
            self.assertTrue(context['completed'])
            self.assertEqual(context['nominal_successes'], 3)
            self.assertFalse(context['all_nominal_sources_successful'])
            self.assertEqual(old, (h / 'report.json').read_bytes())
            self.assertTrue((Path(context['collection']) / 'reference_lineage.json').exists())
            child = next(c for c in commands if '--init-state-ids' in c)
            start = child.index('--init-state-ids')
            self.assertEqual(child[start + 1:start + 3], ['3', '4'])
            self.assertFalse(any('screen_gripper_dropout.py' in str(c[2]) for c in commands if len(c) > 2))

    def test_successful_collection_launches_screen_with_exact_new_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            h, d, _, _ = self.evidence(root)
            commands = []
            identity = {'pid': 999, 'start_ticks': '12345', 'boot_id': 'boot-id'}
            def run(command, **kwargs):
                commands.append(command)
                if command[0] == 'git':
                    return SimpleNamespace(stdout='commit\n' if command[1] == 'rev-parse' else '', returncode=0)
                if '--output' in command:
                    destination = Path(command[command.index('--output') + 1])
                    destination.mkdir()
                    report = {'completed': True, 'all_available_replay_controls_match': True,
                              'episodes': [{'task_id': task, 'init_state_id': init, 'success': True}
                                           for task, init in [(4, 3), (4, 4), (7, 3), (7, 4)]]}
                    (destination / 'report.json').write_text(json.dumps(report))
                return SimpleNamespace(returncode=0)
            arguments = ['collect_session_reference.py', '--history-run', str(h), '--diagnostic-run', str(d),
                         '--screen-after']
            with mock.patch.object(sys, 'argv', arguments), mock.patch.object(Path, 'home', return_value=root), \
                    mock.patch.object(refresh, 'server_identity', return_value=identity), \
                    mock.patch.object(refresh.subprocess, 'run', side_effect=run), mock.patch('builtins.print'):
                refresh.main()
            child = next(c for c in commands if len(c) > 2 and Path(c[2]).name == 'screen_gripper_dropout.py')
            collection = next((root / 'misc/runs').glob('session_reference_*/collection'))
            self.assertEqual(Path(child[child.index('--run') + 1]), collection)


if __name__ == '__main__':
    unittest.main()

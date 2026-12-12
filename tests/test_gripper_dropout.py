"""Fault timing, sham fidelity and applied-action replay regressions."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_gripper_dropout as pilot


class OperationalSpaceController:
    output_max = np.array([.05, .05, .05, .5, .5, .5])
    output_min = -output_max


class Gripper:
    def format_action(self, action):
        return action


class Env:
    def __init__(self):
        self.robots = [SimpleNamespace(controller=OperationalSpaceController(), gripper=Gripper())]
        self.env = SimpleNamespace(action_spec=(-np.ones(7), np.ones(7)), control_freq=20)
        self.reset()

    def reset(self):
        self.tick, self.width, self.secured = -10, .08, False

    def set_init_state(self, initial):
        self.reset()

    def obs(self):
        return {'robot0_eef_pos': np.array([self.tick * .001, 0., 0.]),
                'robot0_eef_quat': np.array([0., 0., 0., 1.]),
                'robot0_gripper_qpos': np.array([self.width / 2, -self.width / 2]),
                'agentview_image': np.zeros((8, 8, 3), dtype=np.uint8),
                'robot0_eye_in_hand_image': np.zeros((8, 8, 3), dtype=np.uint8)}

    def get_sim_state(self):
        return np.array([self.tick, self.width, float(self.secured)])

    def step(self, action):
        self.width = max(0., self.width - .01) if action[-1] > .5 else min(.08, self.width + .01)
        if self.tick == 8 and action[-1] > .5:
            self.secured = True
        self.tick += 1
        return self.obs(), 0., False, {}

    def check_success(self):
        return self.tick >= 20 and self.secured

    def close(self):
        pass


def requested(step):
    return np.array([.1, 0., 0., 0., 0., 0., 1.0048 if step >= 4 else -.999])


def inputs(obs, instruction, seed, ref, numpy):
    return {'position': obs['robot0_eef_pos'].copy(), 'gripper': obs['robot0_gripper_qpos'].copy(),
            'prompt': instruction, 'misc_policy_seed': seed}


class Client:
    def infer(self, request):
        step = int(round(request['position'][0] * 1000))
        return {'actions': np.stack([requested(k) for k in range(step, step + 5)]),
                'misc_policy_seed': request['misc_policy_seed'], 'misc_seed_protocol': pilot.base.shared.PROTOCOL}


class Audit:
    json_default = staticmethod(lambda value: value.item())
    write_json = staticmethod(pilot.base.provenance.write_json)
    native_handles = staticmethod(lambda *args: (None, None))
    model_fingerprint = staticmethod(lambda model: 'fp')

    @staticmethod
    def capture(env, *args):
        return {'legacy': env.get_sim_state().copy()}

    @staticmethod
    def restore(env, snapshot):
        state = snapshot['legacy']
        env.tick, env.width, env.secured = int(state[0]), float(state[1]), bool(state[2])
        return env.obs()

    @staticmethod
    def replay(env, snapshot, protocol, actions, expected, success, spec, mujoco, numpy, atol, path):
        Audit.restore(env, snapshot)
        observed = [env.get_sim_state().copy()]
        for action in actions:
            env.step(action)
            observed.append(env.get_sim_state().copy())
        # This exercises fault-action replay without re-running the fault injector.
        matched = np.allclose(np.stack(observed), expected, rtol=0, atol=atol)
        return {'matched_within_tolerance': bool(matched and env.check_success() == success)}


class DropoutTests(unittest.TestCase):
    def test_trigger_window_no_retrigger_and_pose_preservation(self):
        fault = pilot.Dropout(5)
        for step in range(16):
            action = requested(step)
            original = action.copy()
            applied, active = fault.apply(action, step, np)
            np.testing.assert_array_equal(action, original)
            np.testing.assert_array_equal(action[:6], applied[:6])
            self.assertEqual(active, 4 <= step < 9)
            self.assertEqual(applied[-1], -1. if active else action[-1])
        self.assertEqual(fault.trigger_step, 4)
        self.assertEqual(fault.state(16)['next_action_step'], 16)

    def test_sham_and_zero_step_trigger(self):
        for duration in pilot.DURATIONS:
            f = pilot.Dropout(duration)
            action = requested(4)
            applied, active = f.apply(action, 0, np)
            self.assertEqual(f.trigger_step, 0)
            self.assertEqual(active, duration > 0)
            if duration == 0:
                np.testing.assert_array_equal(applied, action)
        f = pilot.Dropout(15); f.trigger_step = 52
        self.assertEqual(f.checkpoint_steps(), {55, 70, 80})

    def test_invalid_action_rejected(self):
        for bad in [np.ones(6), np.full(7, np.nan)]:
            with self.assertRaises(ValueError):
                pilot.Dropout(5).apply(bad, 0, np)

    def reference(self):
        e = Env(); e.tick = 0
        states, actions, positions, quats, fingers, queries = [], [], [], [], [], []
        for step in range(21):
            obs = e.obs()
            states.append(e.get_sim_state()); positions.append(obs['robot0_eef_pos'])
            quats.append(obs['robot0_eef_quat']); fingers.append(obs['robot0_gripper_qpos'])
            if step == 20:
                break
            if step % 5 == 0:
                seed = pilot.base.collector.request_seed(4, 3, step)
                request = inputs(obs, 'task', seed, None, np)
                queries.append({'step': step, 'policy_seed': seed,
                                'input_sha256': pilot.base.shared.input_digest(request, np)})
            a = requested(step); e.step(a); actions.append(a)
        reference = dict(states=np.stack(states), actions=np.stack(actions), eef_positions=np.stack(positions),
                         eef_quaternions=np.stack(quats), gripper_positions=np.stack(fingers))
        episode = {'task_id': 4, 'init_state_id': 3, 'completed': True, 'success': True, 'steps': 20,
                   'policy_queries': queries, 'init_state_sha256': hashlib.sha256(np.array([1.]).tobytes()).hexdigest(),
                   'controller_output_min': OperationalSpaceController.output_min.tolist(),
                   'controller_output_max': OperationalSpaceController.output_max.tolist(),
                   'model_fingerprint': 'fp', 'goal_implementation_sha256': {'goal': 'hash'}}
        return episode, reference

    def run_mock(self, duration, folder, episode, reference, client=None):
        suite = SimpleNamespace(get_task=lambda task: 'task', get_task_init_states=lambda task: [np.array([1.])] * 5)
        ref = SimpleNamespace(_get_libero_env=lambda *args: (Env(), 'task'), LIBERO_DUMMY_ACTION=[0.] * 6 + [-1.])
        images = SimpleNamespace(mimwrite=lambda *a, **kw: None, imwrite=lambda *a, **kw: None)
        with mock.patch.object(pilot.base.shared, 'request', side_effect=inputs), \
                mock.patch.object(pilot.base.shared, 'restored_observation', side_effect=lambda env, snap, *a: Audit.restore(env, snap)), \
                mock.patch.object(pilot.base.collector, 'offline_labels', side_effect=lambda *a: {'step': a[-1]}), \
                mock.patch.object(pilot.base.collector.geometry, 'simple_on_goals', return_value=[['on', 'bowl', 'plate']]), \
                mock.patch.object(pilot.base.collector.geometry, 'source_record', return_value=('source', {'goal': 'hash'})):
            return pilot.execute(None, {'simulator_seed': 7, 'settle_steps': 10}, {'atol': 1e-8},
                episode, reference, duration, 0, folder, suite, client or Client(), Audit, ref, 0, None, np, images)

    def test_clean_fidelity_fault_replay_and_repeats(self):
        episode, reference = self.reference()
        self.assertEqual(pilot.check_reference(episode, reference, np), 4)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            clean = self.run_mock(0, root / 'clean', episode, reference)
            self.assertTrue(clean[0]['nominal_control']['matched'])
            self.assertTrue(clean[0]['success'])
            for duration in (5, 15):
                left = self.run_mock(duration, root / ('fault%d' % duration), episode, reference)
                right = self.run_mock(duration, root / ('repeat%d' % duration), episode, reference)
                self.assertEqual(left[0]['overridden_steps'], duration)
                self.assertEqual(left[0]['steps'], 220)
                self.assertFalse(left[0]['success'])
                self.assertTrue(left[0]['replay_controls'])
                self.assertTrue(all(c['matched_within_tolerance'] for c in left[0]['replay_controls']))
                self.assertTrue(pilot.repeat_match(left, right, np, 1e-8)['matched'])
                np.testing.assert_array_equal(left[1]['requested_actions'][:, :6], left[1]['applied_actions'][:, :6])

    def test_sham_divergence_rejected(self):
        episode, reference = self.reference()
        reference['actions'][15, 0] += .01
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / 'bad_sham'
            with self.assertRaisesRegex(RuntimeError, 'Clean sham'):
                self.run_mock(0, folder, episode, reference)
            result = json.loads((folder / 'report.json').read_text())
            self.assertFalse(result['completed'])
            self.assertIn('error', result)

    def test_live_diagnostics_distinguish_historical_and_repeat_drift(self):
        class ChangedClient(Client):
            def __init__(self, varying):
                self.calls = 0
                self.varying = varying

            def infer(self, request):
                self.calls += 1
                result = super().infer(request)
                result['actions'][:, 0] += .0001 * (self.calls if self.varying else 1)
                return result
        episode, reference = self.reference()
        with tempfile.TemporaryDirectory() as temporary:
            for varying in (False, True):
                folder = Path(temporary) / str(varying)
                with mock.patch('builtins.print'), self.assertRaisesRegex(RuntimeError, 'Pre-fault policy action differs'):
                    self.run_mock(0, folder, episode, reference, ChangedClient(varying))
                info = json.loads((folder / 'action_mismatch.json').read_text())
                self.assertEqual(info['step'], 0)
                self.assertEqual(info['applied_actions_before_mismatch'], 0)
                self.assertTrue(info['query_matches_source'])
                self.assertEqual(info['request_digest_at_diagnostic'], info['original_query_input_digest'])
                self.assertEqual(len(info['live_repeated_requests']), 2)
                differences = [x['maximum_difference_from_first_live_chunk'] for x in info['live_repeated_requests']]
                self.assertTrue(all(x['seed_acknowledged'] for x in info['live_repeated_requests']))
                if varying:
                    self.assertTrue(all(x > 1e-7 for x in differences))
                else:
                    self.assertEqual(differences, [0., 0.])
                self.assertTrue((folder / 'mismatch_request.npz').is_file())


if __name__ == '__main__':
    unittest.main()

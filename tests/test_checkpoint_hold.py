"""Controller mathematics and logging regressions; no simulator installation needed."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compare_checkpoint_hold as hold


def set_goal_orientation(delta, current):
    return Rotation.from_rotvec(delta).as_matrix() @ current


class FakeController:
    impedance_mode = 'fixed'
    use_delta = use_ori = True
    position_limits = orientation_limits = None
    output_max = np.array([.05, .05, .05, .5, .5, .5])
    output_min = -output_max

    def set_goal(self, action):
        return set_goal_orientation(action[3:6], np.eye(3))


class FakeEnv:
    def __init__(self, drift=.001):
        self.robots = [type('Robot', (), {'controller': FakeController()})()]
        self.drift = drift
        self.reset()

    def reset(self):
        self.tick = 0
        self.position = np.zeros(3)
        self.quaternion = np.array([0., 0., 0., 1.])
        return self.observation()

    def observation(self):
        return {'robot0_eef_pos': self.position.copy(), 'robot0_eef_quat': self.quaternion.copy(),
                'robot0_gripper_qpos': np.array([.02, -.02]),
                'agentview_image': np.zeros((8, 8, 3), dtype=np.uint8),
                'robot0_eye_in_hand_image': np.zeros((8, 8, 3), dtype=np.uint8)}

    def get_sim_state(self):
        return np.concatenate(([self.tick], self.position, self.quaternion))

    def check_success(self):
        return False

    def step(self, action):
        self.tick += 1
        self.position += np.array([self.drift, 0., 0.]) + np.asarray(action[:3]) * .05
        self.quaternion = (Rotation.from_rotvec(np.asarray(action[3:6]) * .5) *
                           Rotation.from_quat(self.quaternion)).as_quat()
        return self.observation(), 0., False, {}


class HoldTests(unittest.TestCase):
    def test_rotation_conventions_and_feedback_inverse(self):
        for convention in ('left', 'right'):
            def helper(delta, current):
                update = Rotation.from_rotvec(delta).as_matrix()
                return update @ current if convention == 'left' else current @ update
            self.assertEqual(hold.orientation_convention(helper, Rotation, np), convention)
            target = Rotation.from_euler('xyz', [.2, -.1, .4]).as_quat()
            current = Rotation.from_euler('xyz', [.21, -.12, .405]).as_quat()
            obs = {'robot0_eef_pos': np.zeros(3), 'robot0_eef_quat': current}
            action, _ = hold.feedback_action(obs, np.zeros(3), target, 1.004804639,
                                              convention, Rotation, np)
            np.testing.assert_allclose(helper(action[3:6] * .5, Rotation.from_quat(current).as_matrix()),
                                       Rotation.from_quat(target).as_matrix(), atol=1e-12)
            self.assertEqual(action[-1], 1.004804639)

    def test_caps_and_orientation_refresh(self):
        obs = {'robot0_eef_pos': np.ones(3), 'robot0_eef_quat': np.array([0., 0., 0., 1.])}
        action, flags = hold.feedback_action(obs, np.zeros(3), obs['robot0_eef_quat'], -1.002,
                                             'left', Rotation, np)
        self.assertLessEqual(np.linalg.norm(action[:3]), hold.TRANSLATION_INPUT_NORM_CAP + 1e-12)
        self.assertLessEqual(np.linalg.norm(action[3:6]), hold.ROTATION_INPUT_NORM_CAP + 1e-12)
        self.assertTrue(flags['translation_input_capped'])
        self.assertTrue(flags['orientation_refresh_offset_used'])
        self.assertGreater(np.linalg.norm(action[3:6]), 0)
        self.assertEqual(action[-1], -1.002)

    def test_float32_quaternion_helper(self):
        def helper(delta, current):
            q = Rotation.from_rotvec(delta).as_quat().astype(np.float32)
            return Rotation.from_quat(q).as_matrix() @ current
        diagnostics = hold.orientation_diagnostics(helper, Rotation, np)
        self.assertGreater(diagnostics['maximum_matrix_errors']['left'], 1e-10)
        self.assertLess(diagnostics['maximum_matrix_errors']['left'], hold.ORIENTATION_MATRIX_ATOL)
        self.assertEqual(hold.orientation_convention(helper, Rotation, np), 'left')
        self.assertGreater(diagnostics['maximum_matrix_errors']['right'], 100 * hold.ORIENTATION_MATRIX_ATOL)

    def test_unknown_orientation_helper_rejected(self):
        with self.assertRaises(ValueError):
            hold.orientation_convention(lambda delta, current: np.eye(3), Rotation, np)

    def test_nonfinite_rejected(self):
        obs = {'robot0_eef_pos': np.array([np.nan, 0., 0.]),
               'robot0_eef_quat': np.array([0., 0., 0., 1.])}
        with self.assertRaises(ValueError):
            hold.feedback_action(obs, np.zeros(3), obs['robot0_eef_quat'], 1., 'left', Rotation, np)

    def test_probe_logging_repeat_and_post_step_limit(self):
        class Audit:
            json_default = staticmethod(lambda value: value.item())
            native_handles = staticmethod(lambda *args: (None, None))
            write_json = staticmethod(hold.base.provenance.write_json)
        class Images:
            mimwrite = staticmethod(lambda path, frames, fps: None)
            imwrite = staticmethod(lambda path, frame: None)
        with tempfile.TemporaryDirectory() as temporary, \
                mock.patch.object(hold.base.shared, 'restored_observation', side_effect=lambda env, *a: env.reset()), \
                mock.patch.object(hold.base.shared, 'observation_digest', return_value='same'), \
                mock.patch.object(hold.base.collector, 'offline_labels', return_value={'offline': True}):
            root = Path(temporary)
            for mode in hold.MODES:
                runs = []
                for repeat in range(2):
                    folder = root / '{}_{}'.format(mode, repeat)
                    folder.mkdir()
                    runs.append(hold.hold_probe(FakeEnv(), {'source_observation_sha256': 'same'},
                                                mode, 1.0048, folder, [], Audit, 0, None, np, Images))
                    with np.load(str(folder / 'trace.npz')) as trace:
                        self.assertEqual(len(trace['states']), len(trace['actions']) + 1)
                        self.assertTrue(np.all(trace['actions'][:, -1] == 1.0048))
                self.assertTrue(hold.base.compare_probe_runs(runs[0], runs[1], np, 1e-8)['matched'])
            folder = root / 'limit'
            folder.mkdir()
            result, states, actions = hold.hold_probe(FakeEnv(.008), {'source_observation_sha256': 'same'},
                                                     'zero_delta', 1., folder, [], Audit, 0, None, np, Images)
            self.assertEqual(result['stop_reason'], 'post_step_displacement_limit')
            self.assertEqual(len(actions), 2)
            self.assertEqual(len(states), 3)


if __name__ == '__main__':
    unittest.main()

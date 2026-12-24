from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import branch_fault_recovery as branch


class FakeEnv:
    """State is (step count, sum of actions); succeeds after `goal` steps."""

    def __init__(self, goal=10**6):
        self.goal = goal
        self.state = np.zeros(2)
        self.applied = []

    def get_sim_state(self):
        return self.state.copy()

    def check_success(self):
        return self.state[0] >= self.goal

    def step(self, action):
        self.applied.append(np.array(action))
        self.state = self.state + [1, sum(action)]
        return observation(), 0, False, {}


def observation():
    return {"agentview_image": np.zeros((2, 2, 3), dtype=np.uint8)}


def closing_at(close_step):
    def query(step, obs):
        chunk = np.zeros((5, 7))
        chunk[:, -1] = [1.0 if step + i >= close_step else -1.0 for i in range(5)]
        return chunk, "digest-{}".format(step)
    return query


class BranchTests(unittest.TestCase):
    def test_drop_window_starts_after_close_and_leaves_pose_unchanged(self):
        fault = branch.Dropout(delay=3, duration=2)
        requested = np.array([0.1, 0.2, 0.3, 0, 0, 0, 1.0])
        results = [fault.apply(requested, step, np) for step in range(10, 17)]
        self.assertEqual([active for _, active in results], [False, False, False, True, True, False, False])
        self.assertTrue(all(np.array_equal(a[:6], requested[:6]) for a, _ in results))
        self.assertEqual(results[3][0][-1], -1.0)
        self.assertFalse(fault.finished(14))
        self.assertTrue(fault.finished(15))

    def test_trunk_stops_at_first_boundary_after_fault(self):
        env = FakeEnv()
        fault = branch.Dropout(delay=4, duration=3)
        row = branch.run_segment(env, observation(), 0, closing_at(8), np,
                                 fault=fault, stop_at_decision=True)[0]
        # close at 8, fault covers 12..14, next boundary is 15
        self.assertEqual((row["stop_reason"], row["end_step"]), ("decision_point", 15))
        self.assertEqual([int(a[-1]) for a in env.applied[11:15]], [1, -1, -1, -1])
        self.assertEqual(row["last_requested_gripper"], 1.0)

    def test_branches_query_at_aligned_steps(self):
        for arm, first_query in (("continue", "digest-15"), ("hold", "digest-25"), ("retreat", "digest-25")):
            env = FakeEnv()
            row = branch.run_segment(env, observation(), 15, closing_at(0), np, arm=arm, last_gripper=1.0)[0]
            self.assertEqual(row["input_sha256"][0], first_query)
            self.assertEqual(row["end_step"], branch.DEADLINE)
        self.assertEqual(env.applied[0][2], 0.2)
        self.assertEqual(env.applied[0][-1], -1.0)

    def test_home_runs_forty_steps_before_asking_the_policy(self):
        env = FakeEnv()
        row = branch.run_segment(env, observation(), 15, closing_at(0), np, arm="home",
                                 homing=lambda obs: np.full(7, 0.5), deadline=70)[0]
        self.assertEqual(row["input_sha256"][0], "digest-55")
        self.assertEqual(row["end_step"], 70)
        self.assertTrue(all(a[0] == 0.5 for a in env.applied[:40]))

    def test_home_action_points_toward_the_start_and_opens(self):
        from scipy.spatial.transform import Rotation
        start = Rotation.from_euler("xyz", [0.1, 0.2, 0.3]).as_quat()
        now = {"robot0_eef_pos": np.array([0.3, 0.0, 1.0]), "robot0_eef_quat": start}
        action = branch.home_action(now, (np.array([0.0, 0.0, 1.0]), start), "left", Rotation, np)
        np.testing.assert_allclose(action, [-1, 0, 0, 0, 0, 0, -1], atol=1e-12)

    def test_nudge_moves_once_at_first_close_and_keeps_actions(self):
        env, moved = FakeEnv(), []
        fault = branch.MissedGrasp(lambda: moved.append(len(env.applied)), wait=12)
        row = branch.run_segment(env, observation(), 0, closing_at(8), np,
                                 fault=fault, stop_at_decision=True)[0]
        self.assertEqual(moved, [8])
        # close at 8, wait 12, decision at 20
        self.assertEqual((row["stop_reason"], row["end_step"]), ("decision_point", 20))
        self.assertTrue(all(a[-1] == 1.0 for a in env.applied[8:]))

    def test_nudge_direction_is_fixed_per_case_with_the_requested_length(self):
        first = branch.nudge_offset(4, 1, 0.06, np)
        np.testing.assert_array_equal(first, branch.nudge_offset(4, 1, 0.06, np))
        self.assertAlmostEqual(float(np.linalg.norm(first)), 0.06)
        self.assertFalse(np.allclose(first, branch.nudge_offset(4, 2, 0.06, np)))

    def test_history_records_what_was_sensed_and_requested_before_the_fault(self):
        class Sensing(FakeEnv):
            def step(self, action):
                super().step(action)
                return proprio(self.state[0]), 0, False, {}

        def proprio(step):
            return dict(observation(), robot0_eef_pos=np.full(3, step), robot0_eef_quat=np.zeros(4),
                        robot0_gripper_qpos=np.zeros(2))
        history = []
        fault = branch.Dropout(delay=1, duration=2)
        row, actions = branch.run_segment(Sensing(), proprio(0), 0, closing_at(0), np, fault=fault,
                                          stop_at_decision=True, history=history)[:2]
        self.assertEqual(len(history), row["end_step"])
        self.assertEqual([r["robot0_eef_pos"][0] for r in history], list(range(row["end_step"])))
        self.assertEqual((history[1]["requested_action"][-1], actions[1][-1]), (1.0, -1.0))

    def test_resume_keeps_finished_cases_of_the_same_experiment_only(self):
        settings = {"fault": "nudge", "inits": [3], "output": "a"}
        old = {"script_sha256": "s", "settings": settings,
               "cases": [{"branches": {}}, {"ineligible": "x"}, {"invalid": "y"}, {"error": "boom"}]}
        kept = branch.resume_cases(old, dict(settings, inits=[3, 4]), "s")
        self.assertEqual(kept, old["cases"][:3])
        with self.assertRaises(RuntimeError):
            branch.resume_cases(old, dict(settings, fault="drop"), "s")
        with self.assertRaises(RuntimeError):
            branch.resume_cases(old, settings, "changed")

    def test_interrupted_case_files_are_kept(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            case = Path(folder) / "case"
            for _ in range(2):
                case.mkdir()
                branch.set_aside(case)
            self.assertEqual(sorted(p.name for p in Path(folder).iterdir()),
                             ["case.partial1", "case.partial2"])

    def test_replan_opens_without_moving_and_only_new_arms_change_seed(self):
        env = FakeEnv()
        row = branch.run_segment(env, observation(), 15, closing_at(0), np, arm="replan",
                                 last_gripper=1.0, deadline=40)[0]
        self.assertEqual(row["input_sha256"][0], "digest-25")
        self.assertTrue(all(np.array_equal(a, [0, 0, 0, 0, 0, 0, -1]) for a in env.applied[:10]))
        same = branch.policy_seed(1, 2, 15, branch.policy_salt("continue"))
        self.assertEqual(same, branch.policy_seed(1, 2, 15))
        self.assertEqual(same, branch.policy_seed(1, 2, 15, branch.policy_salt("home")))
        self.assertNotEqual(same, branch.policy_seed(1, 2, 15, branch.policy_salt("reseed")))

    def test_hold_keeps_gripper_command(self):
        action = branch.macro_action("hold", 1.0, 0.2, np)
        self.assertEqual(action.tolist(), [0, 0, 0, 0, 0, 0, 1.0])

    def test_repeat_check_rejects_a_changed_action(self):
        first = branch.run_segment(FakeEnv(goal=20), observation(), 0, closing_at(5), np)
        second = branch.run_segment(FakeEnv(goal=20), observation(), 0, closing_at(5), np)
        self.assertTrue(branch.repeat_check(first, second, np, 1e-8)["matched"])
        third = branch.run_segment(FakeEnv(goal=20), observation(), 0, closing_at(6), np)
        changed = branch.repeat_check(first, third, np, 1e-8)
        self.assertFalse(changed["matched"])
        # Gripper closes one step later: action 5 differs, so state 6 differs.
        self.assertEqual(changed["first_action_mismatch_step"], 5)
        self.assertEqual(changed["first_state_mismatch_index"], 6)
        self.assertIsNone(changed["first_input_mismatch_query"])

    def test_same_state_gets_the_first_images_again(self):
        cache = branch.ImageCache()

        def inputs(pixel):
            return {"observation/image": np.array([pixel]), "observation/wrist_image": np.array([7]),
                    "prompt": "p"}
        state = np.array([1.0, 2.0])
        self.assertEqual(cache.apply(state, inputs(10))["observation/image"][0], 10)
        self.assertEqual(cache.apply(state.copy(), inputs(11))["observation/image"][0], 10)
        self.assertEqual(cache.apply(state + 1e-12, inputs(12))["observation/image"][0], 12)
        self.assertEqual(cache.reused, 1)

    def test_summary_counts_rescue_and_harm(self):
        def case(c, h, r):
            return {"branches": {"continue": {"success": c}, "hold": {"success": h},
                                 "retreat": {"success": r}, "home": {"success": r},
                                 "reseed": {"success": c}, "replan": {"success": r}}}
        summary = branch.summarize([case(False, False, True), case(True, True, False), {"ineligible": "x"}])
        self.assertEqual(summary["eligible_cases"], 2)
        self.assertEqual(summary["retreat"], {"successes": 1, "rescued": 1, "harmed": 1})


if __name__ == "__main__":
    unittest.main()

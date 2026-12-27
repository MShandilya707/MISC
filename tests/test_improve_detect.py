from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import improve_detect as imp


class ImproveDetectTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.pos, self.grip = rng.random((60, 3)), rng.random((60, 2)) * 0.04
        self.actions = rng.random((60, 7)) - 0.5

    def test_clues_use_no_future_values(self):
        before = imp.clues(self.pos, self.grip, self.actions, 30, 0.01)
        pos, grip, actions = self.pos.copy(), self.grip.copy(), self.actions.copy()
        pos[31:], grip[31:], actions[30:] = 9.0, 9.0, -9.0
        np.testing.assert_array_equal(before, imp.clues(pos, grip, actions, 30, 0.01))

    def test_backup_keeps_both_within_one_budget(self):
        rng = np.random.default_rng(1)
        runs = [{"failed": False, "times": np.arange(30, int(rng.integers(80, 300)), 5)} for _ in range(200)]
        scores = [rng.random(len(r["times"])) for r in runs]
        for share in imp.BACKUP:
            cut, limit = imp.cuts(scores, runs, share)
            alarms = [imp.combined_alarm(s, r["times"], cut, limit) for s, r in zip(scores, runs)]
            self.assertLessEqual(sum(a is not None for a in alarms), int(imp.BUDGET * len(runs)))

    def test_time_limit_fires_when_detector_is_silent(self):
        times = np.arange(30, 330, 5)
        self.assertEqual(imp.combined_alarm(np.zeros(len(times)), times, 0.5, 240), 240)
        self.assertEqual(imp.combined_alarm(np.ones(len(times)), times, 0.5, 240), 30)

    def test_delay_counts_a_miss_as_the_deadline(self):
        runs = [{"failed": True}, {"failed": True}, {"failed": False}]
        self.assertEqual(imp.delay([100, None, 50], runs), 215.0)


if __name__ == "__main__":
    unittest.main()

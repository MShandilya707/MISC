import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import realtime_monitor as rm


class MonitorTests(unittest.TestCase):
    def test_features_ignore_the_future(self):
        rng = np.random.default_rng(0)
        states, actions = rng.normal(size=(101, 92)), rng.normal(size=(100, 7))
        before = rm.features_at(states, actions, 40, 3)
        states[41:], actions[40:] = 999, 999
        np.testing.assert_array_equal(before, rm.features_at(states, actions, 40, 3))

    def test_alarm_needs_checks_in_a_row(self):
        risk = np.array([0.9, 0.1, 0.9, 0.9, 0.1, 0.8, 0.8, 0.8])
        score = rm.alarm_score(risk, 3)
        self.assertEqual(rm.first_alarm(score, np.arange(8) * 5, 0.8), 35)
        self.assertIsNone(rm.first_alarm(score, np.arange(8) * 5, 0.85))

    def test_threshold_respects_the_interruption_budget(self):
        scores = [np.array([v]) for v in np.arange(10) / 10] + [np.array([1.0])]
        failed = [False] * 10 + [True]
        for budget, allowed in ((0.0, 0), (0.2, 2)):
            cut = rm.threshold_for(scores, failed, budget)
            self.assertEqual(sum(s.max() >= cut for s, f in zip(scores, failed) if not f), allowed)


if __name__ == "__main__":
    unittest.main()

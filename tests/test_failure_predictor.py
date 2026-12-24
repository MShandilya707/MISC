import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import failure_predictor as fp


class PredictorTests(unittest.TestCase):
    def test_auroc(self):
        self.assertEqual(fp.auroc([0, 0, 1, 1], [1, 2, 3, 4]), 1.0)
        self.assertEqual(fp.auroc([0, 1], [5, 5]), 0.5)

    def test_group_never_split(self):
        groups = [3, 3, 4, 4, 5, 6, 7, 8, 9]
        folds = fp.group_folds(groups)
        for group in set(groups):
            self.assertEqual(len({f for f, g in zip(folds, groups) if g == group}), 1)

    def test_crossfit_learns_signal_and_not_noise(self):
        rng = np.random.default_rng(1)
        x = rng.normal(size=(200, 3))
        groups = np.repeat(np.arange(20), 10)
        folds = fp.group_folds(groups)
        y = (x[:, 0] > 0).astype(float)
        self.assertGreater(fp.auroc(y, fp.crossfit(x, y, groups, folds)), 0.95)
        noise = rng.integers(0, 2, 200).astype(float)
        self.assertLess(fp.auroc(noise, fp.crossfit(x, noise, groups, folds)), 0.65)

    def test_intervene_counts(self):
        success = np.array([[1, 0, 0, 0], [0, 1, 1, 1]] * 10, dtype=bool)
        risk = np.array([0.1, 0.9] * 10)
        folds = np.repeat(np.arange(5), 4)
        got = fp.intervene(risk, success, folds, "home")
        self.assertEqual(got, {"successes": 20, "acted": 10, "rescues": 10, "harms": 0})


if __name__ == "__main__":
    unittest.main()

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import action_selector as sel
import failure_predictor as fp


class SelectorTests(unittest.TestCase):
    def test_gram_components_match_direct_pca(self):
        rng = np.random.default_rng(0)
        images = rng.normal(size=(60, 200))
        train = np.arange(40)
        via_gram = sel.Features(np.zeros((60, 0)), images).build(train)
        direct = fp.project(images, np.isin(np.arange(60), train))
        np.testing.assert_allclose(np.abs(via_gram), np.abs(direct), atol=1e-6)

    def test_picks_the_action_that_helps(self):
        # Continue fails when x > 0; action 1 then fixes it, actions 2 and 3 never do.
        rng = np.random.default_rng(1)
        x = rng.normal(size=(200, 2))
        bad = x[:, 0] > 0
        success = np.stack([~bad, bad, np.zeros(200, bool), np.zeros(200, bool)], axis=1)
        groups = np.repeat(np.arange(20), 10)
        train, test = np.flatnonzero(groups < 16), np.flatnonzero(groups >= 16)
        on_train, on_test = sel.predictions(sel.Features(x), success, groups, train, test)
        chosen = sel.per_action(on_train, on_test, success[train], 1.0)
        self.assertGreater(success[test, chosen].mean(), 0.9)

    def test_harm_limit_blocks_a_harmful_rule(self):
        success = np.zeros((10, 4), bool)
        success[:8, 0] = True          # continue succeeds on 8
        success[2:, 1] = True          # action 1: +2 rescues, 2 harms
        success[8:, 2] = True
        everyone = [("never", np.zeros(10, int)), ("always", np.ones(10, int))]
        self.assertEqual(sel.choose_rule(everyone, success, 0.0), "never")


if __name__ == "__main__":
    unittest.main()

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import combine_eval


def fake_runs():
    """Failure shows only in the policy features, from the eighth check on."""
    rng = np.random.default_rng(0)
    runs = []
    for i in range(100):
        failed = i % 4 == 0
        times = np.arange(30, 330 if failed else 30 + 5 * int(rng.integers(15, 40)), 5)
        policy = rng.normal(0, 0.1, (len(times), 4, 8)).astype(np.float16)
        if failed:
            policy[8:, :, 0] += 3
        runs.append({"task": i % 10, "init": i // 10, "fault": ("none", "nudge", "drop", "goal")[i % 4],
                     "failed": failed, "times": times, "x": rng.normal(0, 1, (len(times), 3)),
                     "policy": policy})
    return runs


class CombineTests(unittest.TestCase):
    def test_features_help_when_they_carry_the_signal(self):
        runs = fake_runs()
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            out = Path(tmp) / "c.json"
            found = combine_eval.evaluate(runs, out)
            saved = json.loads(out.read_text())
        self.assertEqual(saved["splits_done"], 25)
        plain = found["starts | logistic readings | 0.05"]
        both = found["starts | chosen | 0.05"]
        self.assertLess(both["delay"], plain["delay"])
        self.assertGreater(both["caught"], plain["caught"])

    def test_components_use_training_runs_only(self):
        runs = fake_runs()
        before = combine_eval.add_policy(runs, range(50), 4)[0]["x"]
        for run in runs[50:]:
            run["policy"] = run["policy"] * 0 + 99
        np.testing.assert_allclose(before, combine_eval.add_policy(runs, range(50), 4)[0]["x"])


if __name__ == "__main__":
    unittest.main()

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_eval as de


class DetectTests(unittest.TestCase):
    def test_readings_ignore_the_future(self):
        rng = np.random.default_rng(0)
        arrays = [rng.normal(size=(80, n)) for n in (3, 4, 2, 7)]
        before = de.readings(*arrays, 40, 2)
        for a in arrays[:3]:
            a[41:] = 999
        arrays[3][40:] = 999
        np.testing.assert_array_equal(before, de.readings(*arrays, 40, 2))

    def test_disagreement_is_zero_for_consistent_plans(self):
        plan = np.arange(40.0)[:, None] * np.ones((1, 7))
        chunks = np.stack([plan[i:i + 10] for i in (0, 5, 10)])
        np.testing.assert_array_equal(de.disagreement(chunks), np.zeros(3))
        chunks[2] += 1
        self.assertGreater(de.disagreement(chunks)[2], 0)

    def test_held_out_fault_and_tasks_never_in_training(self):
        runs = [{"init": i, "task": t, "fault": f}
                for i in range(5) for t in range(10) for f in ("none",) + de.FAULTS]
        groups = set()
        for group, train, test in de.splits(runs):
            groups.add(group)
            self.assertFalse(set(train) & set(test))
            if group.startswith("fault"):
                kind = group.split()[1]
                self.assertNotIn(kind, {runs[i]["fault"] for i in train})
                self.assertIn(kind, {runs[i]["fault"] for i in test})
            if group == "tasks":
                self.assertFalse({runs[i]["task"] for i in train} & {runs[i]["task"] for i in test})
            else:
                self.assertFalse({runs[i]["init"] for i in train} & {runs[i]["init"] for i in test})
        self.assertEqual(groups, {"starts", "tasks", "fault nudge", "fault drop", "fault goal"})

    def test_whole_evaluation_finds_an_obvious_signal(self):
        rng = np.random.default_rng(1)
        runs = []
        for init in range(5):
            for task in range(10):
                for fault in ("none",) + de.FAULTS:
                    failed = fault != "none" and task % 2 == 0
                    times = np.arange(30, 80, 5)
                    x = rng.normal(size=(len(times), 4))
                    x[:, 0] += 4 * failed
                    start = len(runs) * len(times)
                    runs.append({"init": init, "task": task, "fault": fault, "failed": failed, "x": x,
                                 "times": times, "chunk": times * 0.1,
                                 "rows": slice(start, start + len(times))})
        features = de.torch.from_numpy(rng.normal(size=(len(runs) * 10, 64)).astype(np.float16))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "r.json"
            result = de.evaluate(runs, features, out, ("logistic readings", "gru readings+images"))
            self.assertEqual(json.loads(out.read_text())["splits_done"], 25)
        for model in ("logistic readings", "gru readings+images"):
            s = result["starts | {} | 0.1".format(model)]
            self.assertGreater(s["caught"], 0.8 * s["failures"], model)
            self.assertLess(s["interrupted"], 0.3 * s["successes"], model)


if __name__ == "__main__":
    unittest.main()

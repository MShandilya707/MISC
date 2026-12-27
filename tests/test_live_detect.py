import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import live_detect
from test_collect_detection import CollectTests

WIDTH = len(live_detect.readings(np.zeros((31, 3)), np.zeros((31, 4)), np.zeros((31, 2)),
                                 np.zeros((30, 7)), 30, 0))


def model(threshold):
    """Risk is 0.5 whatever the inputs, so only the threshold decides."""
    return {"mean": np.zeros(WIDTH), "scale": np.ones(WIDTH),
            "weights": np.zeros(WIDTH + 1), "threshold": np.array(threshold)}


class LiveDetectTests(unittest.TestCase):
    def test_monitor_runs_inside_collection(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, saved = Path(tmp) / "run", Path(tmp) / "model.npz"
            np.savez(str(saved), **model(0.4))
            printed = CollectTests.run_main(None, out, ["--monitor", str(saved), "--faults", "drop"])
            self.assertEqual(printed.count("ALARM at step"), 1)
            label = json.loads(next(out.glob("drop_*.json")).read_text())
            found = label["monitor"]
            self.assertEqual(found["alarm_step"], 40)          # checks at 30, 35, 40
            self.assertEqual(found["steps_after_fault"], 20)
            self.assertEqual([c[0] for c in found["risk"]], list(range(30, label["end_step"], 5)))
            summary = live_detect.summarise([label])
            self.assertEqual(summary["drop"]["interrupted"], 1)
            self.assertEqual(summary["timing"]["time_between_checks_ms"], 250)

    def test_no_alarm_below_threshold(self):
        monitor = live_detect.Monitor(model(0.6), task=0)
        observation = {"robot0_eef_pos": np.zeros(3), "robot0_eef_quat": np.zeros(4),
                       "robot0_gripper_qpos": np.zeros(2)}
        history = []
        for step in range(60):
            if step % 5 == 0:
                self.assertFalse(monitor.check(step, history, observation))
            history.append(dict(observation, requested_action=np.zeros(7)))
        self.assertIsNone(monitor.alarm_step)
        self.assertEqual(len(monitor.checks), 6)

    def test_refuses_history_of_the_wrong_length(self):
        with self.assertRaises(RuntimeError):
            live_detect.Monitor(model(0.6), 0).check(30, [], {})


if __name__ == "__main__":
    unittest.main()

import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import live_detect
import serve_seeded_policy as serve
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

    def test_replay_on_saved_runs_matches_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, saved = Path(tmp) / "run", Path(tmp) / "model.npz"
            np.savez(str(saved), **model(0.4))
            CollectTests.run_main(None, out, ["--monitor", str(saved)])
            live = [json.loads(p.read_text()) for p in sorted(out.glob("*.json")) if p.name != "settings.json"]
            other = live_detect.replay_folder(out, live_detect.load_model(saved))
        self.assertEqual([x["monitor"]["alarm_step"] for x in live],
                         [x["monitor"]["alarm_step"] for x in other])
        failed = [dict(x, success=False) for x in live]
        later = [dict(x, monitor=dict(x["monitor"], alarm_step=None)) for x in failed]
        self.assertEqual(live_detect.paired(failed, later)[0], 290.0)   # 330 against 40

    def test_time_limit_only_fires_on_runs_that_reach_it(self):
        labels = [{"end_step": e, "success": s, "fault": "none", "analysis_only": {"fault_step": None}}
                  for e, s in ((330, False), (200, True), (241, True), (240, True))]
        found = live_detect.time_limit(labels, 240)
        self.assertEqual([x["monitor"]["alarm_step"] for x in found], [240, None, 240, None])
        summary = live_detect.summarise(found)
        self.assertEqual((summary["all"]["caught"], summary["all"]["interrupted"]), (1, 1))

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


class CombinedTests(unittest.TestCase):
    def test_features_are_used_and_required(self):
        m = model(0.9)
        m.update(feature_mean=np.zeros(8, np.float32), basis=np.ones((8, 1), np.float32),
                 mean=np.zeros(WIDTH + 1), scale=np.ones(WIDTH + 1), weights=np.zeros(WIDTH + 2))
        m["weights"][-2] = 1.0                             # only the feature component counts
        observation = {"robot0_eef_pos": np.zeros(3), "robot0_eef_quat": np.zeros(4),
                       "robot0_gripper_qpos": np.zeros(2)}
        history = [dict(observation, requested_action=np.zeros(7))] * 30
        monitor = live_detect.Monitor(m, 0)
        monitor.check(30, history, observation, np.ones((4, 2), np.float16), 12.0)
        self.assertAlmostEqual(monitor.checks[0][1], 1 / (1 + np.exp(-8)), places=6)
        self.assertEqual(monitor.result(None)["median_feature_ms"], 12.0)
        with self.assertRaises(RuntimeError):
            live_detect.Monitor(m, 0).check(30, history, observation)

    def test_server_adds_features_without_changing_actions(self):
        class Policy:
            _rng = None

            def infer(self, inputs):
                inputs.clear()                              # a transform may consume its input
                return {"actions": self._rng}

        seen = []
        adapter = serve.SeededPolicy(Policy(), lambda s: s * 2,
                                     lambda inputs, seed: seen.append((dict(inputs), seed)) or "f")
        result = adapter.infer({"prompt": "p", "misc_policy_seed": 3})
        self.assertEqual((result["actions"], result["misc_features"]), (6, "f"))
        self.assertEqual(seen, [({"prompt": "p"}, 3)])
        self.assertGreaterEqual(result["misc_feature_ms"], 0)


if __name__ == "__main__":
    unittest.main()

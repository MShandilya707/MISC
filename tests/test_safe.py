from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import branch_fault_recovery as branch
import extract_policy_features as xp
import safe_eval as se


def saved_run(folder, name, task, init, steps=(0, 5, 10)):
    """A tiny run whose saved actions are what the fake policy gives for its seed."""
    label = {"instruction": "put it there", "task_id": task, "init_state_id": init}
    chunks = np.stack([fake_chunk(branch.policy_seed(task, init, s)) for s in steps])
    np.savez(folder / (name + ".npz"), query_step=np.array(steps), query_chunk=chunks,
             query_image=np.zeros((len(steps), 4, 4, 3), np.uint8),
             query_wrist_image=np.zeros((len(steps), 4, 4, 3), np.uint8),
             robot0_eef_pos=np.arange(33.0).reshape(11, 3),
             robot0_eef_quat=np.tile([0.0, 0.0, 0.0, 1.0], (11, 1)),
             robot0_gripper_qpos=np.zeros((11, 2)))
    (folder / (name + ".json")).write_text(json.dumps(label))


def fake_chunk(seed):
    return np.full((10, 7), (seed % 1000) / 1000.0)


def fake_infer(calls):
    def infer(items):
        calls.append(len(items))
        return (np.stack([np.full((4, 3), seed % 7) for _, seed in items]),
                [fake_chunk(seed) for _, seed in items])
    return infer


class ExtractTest(unittest.TestCase):
    def test_inputs_use_the_readings_at_the_query_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved_run(Path(tmp), "none_a", 1, 2)
            with np.load(Path(tmp) / "none_a.npz") as data:
                items = xp.queries(data, json.loads((Path(tmp) / "none_a.json").read_text()))
        np.testing.assert_array_equal(items[1][0]["observation/state"], [15, 16, 17, 0, 0, 0, 0, 0])
        self.assertEqual(items[1][1], branch.policy_seed(1, 2, 5))

    def test_extracts_in_order_and_resumes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, parts, calls = Path(tmp), Path(tmp) / "parts", []
            saved_run(folder, "none_a", 0, 1)
            saved_run(folder, "none_b", 1, 1, steps=(0, 5))
            (folder / "settings.json").write_text("{}")
            result = xp.extract(folder, parts, fake_infer(calls), batch=2)
            self.assertEqual(result["features"].shape, (5, 4, 3))
            np.testing.assert_array_equal(result["query_offsets"], [0, 3, 5])
            count = len(calls)
            xp.extract(folder, parts, fake_infer(calls), batch=2)
            self.assertEqual(len(calls), count)

    def test_diagnosis_names_the_worst_query(self):
        def off_at_second(items):
            features, actions = fake_infer([])(items)
            actions[1][3, 6] += 0.5
            return features, actions

        printed = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(printed):
            saved_run(Path(tmp), "none_a", 0, 1)
            xp.diagnose(Path(tmp), {"good": (fake_infer([]), 8), "bad": (off_at_second, 8)})
        self.assertIn("good max=0.00000 median=0.00000 over_limit=0/3", printed.getvalue())
        self.assertIn("bad max=0.50000 median=0.00000 over_limit=1/3 worst_at_step=5 action_row=3 action_dim=6",
                      printed.getvalue())

    def test_records_a_single_mismatch_without_stopping(self):
        def one_off(items):
            features, actions = fake_infer([])(items)
            actions[0][0, 6] += 0.5
            return features, actions

        printed = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(printed):
            saved_run(Path(tmp), "none_a", 0, 1)
            result = xp.extract(Path(tmp), Path(tmp) / "parts", one_off, batch=8)
        np.testing.assert_allclose(result["differences"], [0.5, 0, 0])
        self.assertIn("over_limit=1 largest=0.50000", printed.getvalue())

    def test_stops_when_the_actions_do_not_match(self):
        def shifted(items):
            features, actions = fake_infer([])(items)
            return features, [a + 0.5 for a in actions]

        with tempfile.TemporaryDirectory() as tmp:
            saved_run(Path(tmp), "none_a", 0, 1)
            with self.assertRaisesRegex(RuntimeError, "differ"):
                xp.extract(Path(tmp), Path(tmp) / "parts", shifted, batch=2)
            self.assertFalse((Path(tmp) / "parts/none_a.npz").exists())


def toy_runs(count=60, seed=0):
    """Failed runs drift in the second feature variant; the other variant is noise."""
    rng = np.random.default_rng(seed)
    runs = []
    for i in range(count):
        failed = i % 3 == 0
        length = 30 if failed else int(rng.integers(12, 20))
        x = rng.normal(0, 0.3, (length, 2, 4))
        if failed:
            x[5:, 1] += 2.0
        runs.append({"failed": failed, "init": i // 6, "task": i % 10, "fault": "none",
                     "times": 30 + 5 * np.arange(length), "policy": x.astype(np.float16)})
    return runs


class DetectorTest(unittest.TestCase):
    def test_choosing_score_does_not_reward_length(self):
        runs = [np.arange(30.0), np.arange(30.0), np.arange(12.0), np.arange(15.0)]
        self.assertEqual(se.auc(runs, [True, True, False, False]), 0.5)

    def test_both_detectors_find_the_useful_feature(self):
        torch.set_num_threads(2)
        runs = toy_runs()
        train, test = np.arange(48), np.arange(48, 60)
        for kind in se.MODELS:
            _, on_test = se.risks(kind, runs, train, test, "cpu", variants=("noise", "drift"),
                                  penalties=(1e-3,), epochs=60)
            after = [s[8:] for s in on_test]   # the drift starts at check 5
            self.assertGreater(se.auc(after, [runs[i]["failed"] for i in test]), 0.95, kind)

    def test_score_at_a_step_ignores_the_future(self):
        runs = toy_runs()
        x = [torch.from_numpy(r["policy"][:, 1].astype(np.float32)) for r in runs]
        for kind in se.MODELS:
            model = se.fit(kind, x, [r["failed"] for r in runs], 1e-3, "cpu", epochs=3)
            np.testing.assert_allclose(model([x[0]])[0][:10], model([x[0][:10]])[0], rtol=1e-5)

    def test_band_holds_finished_runs_at_their_last_score(self):
        mean, spread = se.band([np.array([1.0, 2.0]), np.array([1.0, 2.0, 3.0, 4.0])])
        np.testing.assert_allclose(mean, [1, 2, 2.5, 3])
        self.assertTrue((spread > 0).all())
        self.assertEqual(len(se.against_band(np.zeros(6), mean, spread)), 6)


if __name__ == "__main__":
    unittest.main()

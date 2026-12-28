"""Runs the real main() against the fake simulator from the collection test."""

import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import recover_on_alarm as rec
import test_collect_detection as fake

SUCCESS_AT = 90
set_goal_orientation = None          # looked up in the globals of the controller's set_goal


class Env(fake.Env):
    """Succeeds at step 90, but only after a retry (which opens the gripper) when `stuck`."""

    def __init__(self):
        super().__init__()
        self.opened = False
        controller = type("C", (), {"set_goal": lambda self: None})()
        self.robots = [types.SimpleNamespace(controller=controller)]

    def check_success(self):
        return self.t >= SUCCESS_AT and self.opened

    def step(self, action):
        self.opened = self.opened or (self.t >= 40 and action[-1] < 0)
        return super().step(action)


def model(threshold):
    size = len(rec.live_detect.readings(np.zeros((40, 3)), np.zeros((40, 4)), np.zeros((40, 2)),
                                        np.zeros((40, 7)), 35, 0))
    return {"mean": np.zeros(size), "scale": np.ones(size), "weights": np.zeros(size + 1),
            "threshold": threshold}                       # risk is always 0.5


class RecoverTests(unittest.TestCase):
    def run_main(self, output, threshold):
        ref = types.SimpleNamespace(
            LIBERO_DUMMY_ACTION=[0] * 6 + [-1],
            _get_libero_env=lambda task, size, seed: (Env(), "put the bowl on the plate"),
            image_tools=types.SimpleNamespace(convert_to_uint8=lambda x: x, resize_with_pad=lambda x, h, w: x),
            _quat2axisangle=lambda q: np.zeros(3))
        saved = []

        def restored(env, snapshot, *unused):
            env.t, env.opened = snapshot
            saved.append(snapshot)
            return env.observe()

        current = []
        original = ref._get_libero_env

        def make(task, size, seed):
            env, text = original(task, size, seed)
            current.append(env)
            return env, text

        ref._get_libero_env = make
        audit = types.SimpleNamespace(load_reference=lambda repo: (ref, "abc"),
                                      capture=lambda env, *u: (env.t, env.opened))
        modules = dict(fake.fake_modules(), mujoco=types.SimpleNamespace(
            mjtState=types.SimpleNamespace(mjSTATE_INTEGRATION=0)))
        monitor = output.parent / "model.npz"
        np.savez(str(monitor), **model(threshold))
        printed = io.StringIO()
        with mock.patch.dict(sys.modules, modules), \
                mock.patch.object(rec.branch.portability, "load_helper", lambda path: audit), \
                mock.patch.object(rec.branch.shared, "restored_observation", restored), \
                mock.patch.object(rec.branch.controller_hold, "orientation_convention", lambda *a: "left"), \
                mock.patch.object(rec.branch, "home_action", lambda *a: np.array([0, 0, 0, 0, 0, 0, -1.0])), \
                redirect_stdout(printed):
            rec.main(["--tasks", "0", "--inits", "28", "--faults", "none", "--output", str(output),
                      "--monitor", str(monitor)])
        return printed.getvalue(), saved

    def test_alarm_then_every_response_starts_from_the_same_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            printed, saved = self.run_main(out, 0.4)
            case = json.loads((out / (rec.det.case_name("none", 0, 28) + ".json")).read_text())
            self.assertEqual(case["alarm_step"], 40)          # checks at 30, 35, 40
            self.assertEqual(saved, [(50, False)] * 4)   # step 40 after 10 settling steps
            got = {name: r["success"] for name, r in case["responses"].items()}
            self.assertEqual(got, {"continue": False, "continue_again": False, "hold": False, "retry": True})
            self.assertEqual(case["responses"]["continue"]["end_step"], rec.LONG)
            row = rec.summarise([case])["all"]
            self.assertEqual(row["retry_330"], {"successes": 1, "rescued": 1, "broken": 0})
            self.assertEqual(row["did_not_repeat"], 0)

    def test_no_alarm_leaves_the_run_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            printed, saved = self.run_main(out, 0.9)
            self.assertEqual(saved, [])
            self.assertIn('"alarmed": 0', printed)
            self.assertIn('"missed_failures": 1', printed)

    def test_final_positions_are_refused(self):
        with self.assertRaises(SystemExit):
            rec.parse_args(["--inits", "38", "--output", "x", "--monitor", "y"])


if __name__ == "__main__":
    unittest.main()

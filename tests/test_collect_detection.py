"""Runs the real main() against a fake simulator and policy."""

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
import collect_detection as det


class Sim:
    def __init__(self):
        self.pose = {name: np.zeros(7) for name in ("bowl_joint", "plate_joint")}
        self.data = types.SimpleNamespace(
            get_joint_qpos=lambda j: self.pose[j],
            set_joint_qpos=lambda j, v: self.pose.__setitem__(j, np.array(v)))

    def forward(self):
        pass


class Env:
    def __init__(self):
        self.sim, self.t = Sim(), 0
        joint = lambda name: types.SimpleNamespace(joints=[name])
        self.env = types.SimpleNamespace(
            sim=self.sim, objects_dict={"bowl": joint("bowl_joint"), "plate": joint("plate_joint")},
            parsed_problem={"goal_state": [["on", "bowl", "plate"]]})

    def observe(self):
        image = np.zeros((4, 4, 3), np.uint8)
        return {"agentview_image": image, "robot0_eye_in_hand_image": image,
                "robot0_eef_pos": np.zeros(3), "robot0_eef_quat": np.zeros(4),
                "robot0_gripper_qpos": np.zeros(2)}

    def get_sim_state(self):
        return np.array([self.t, self.sim.pose["bowl_joint"][0]], float)

    def check_success(self):
        return self.t >= 90

    def step(self, action):
        self.t += 1
        return self.observe(), 0, False, {}

    def reset(self):
        self.t = 0

    def set_init_state(self, state):
        pass

    def close(self):
        pass


class Client:
    def __init__(self, **kwargs):
        pass

    def get_server_metadata(self):
        return {"misc_seed_protocol": det.branch.shared.PROTOCOL}

    def infer(self, inputs):
        chunk = np.zeros((10, 7))
        chunk[:, -1] = 1.0
        return {"actions": chunk, "misc_policy_seed": inputs["misc_policy_seed"]}


def fake_modules():
    suite = types.SimpleNamespace(get_task=lambda t: t,
                                  get_task_init_states=lambda t: {i: None for i in range(50)})
    benchmark = types.SimpleNamespace(get_benchmark_dict=lambda: {"libero_spatial": lambda: suite})
    return {"libero": types.ModuleType("libero"),
            "libero.libero": types.SimpleNamespace(benchmark=benchmark),
            "openpi_client": types.ModuleType("openpi_client"),
            "openpi_client.websocket_client_policy": types.SimpleNamespace(WebsocketClientPolicy=Client)}


class CollectTests(unittest.TestCase):
    def run_main(self, output, extra=()):
        ref = types.SimpleNamespace(
            LIBERO_DUMMY_ACTION=[0] * 6 + [-1],
            _get_libero_env=lambda task, size, seed: (Env(), "put the bowl on the plate"),
            image_tools=types.SimpleNamespace(convert_to_uint8=lambda x: x,
                                              resize_with_pad=lambda x, h, w: x),
            _quat2axisangle=lambda q: np.zeros(3))
        audit = types.SimpleNamespace(load_reference=lambda repo: (ref, "abc"))
        printed = io.StringIO()
        with mock.patch.dict(sys.modules, fake_modules()), \
                mock.patch.object(det.branch.portability, "load_helper", lambda path: audit), \
                redirect_stdout(printed):
            det.main(["--tasks", "0", "--inits", "1", "--output", str(output)] + list(extra))
        return printed.getvalue()

    def test_every_fault_runs_saves_and_resumes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            first = self.run_main(out)
            self.assertEqual(first.count("task=0"), 4)
            for kind, fired in (("none", None), ("nudge", 0), ("drop", 20), ("goal", 20)):
                label = json.loads((out / (det.case_name(kind, 0, 1) + ".json")).read_text())
                self.assertEqual(label["analysis_only"]["fault_step"], fired, kind)
                with np.load(out / (det.case_name(kind, 0, 1) + ".npz")) as data:
                    self.assertEqual(len(data["requested_action"]), label["end_step"])
                    self.assertEqual(data["query_step"].tolist(), list(range(0, label["end_step"], 5)))
                    self.assertEqual(data["query_image"].shape[1:], (4, 4, 3))
                    self.assertNotIn("states", data.files)
            again = self.run_main(out)
            self.assertNotIn("task=0", again)
            self.assertIn("SUMMARY fault=drop runs=1 failures=0", again)
            with self.assertRaises(RuntimeError):
                self.run_main(out, ["--goal-distance", "0.05"])


if __name__ == "__main__":
    unittest.main()

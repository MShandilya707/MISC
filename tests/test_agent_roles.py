"""Role arithmetic, and asking with a stand-in agent."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_roles as ar


def run(success, detector, answers, seconds=1.0):
    return {"success": success, "detector_step": detector,
            "answers": [{"step": s, "chance": c, "seconds": seconds} for s, c in answers]}


class RoleTests(unittest.TestCase):
    def test_agent_delay_and_time_limit(self):
        self.assertEqual(ar.agent_alarm(run(False, None, [(60, 10), (90, 80)]), 50), 110)
        self.assertIsNone(ar.agent_alarm(run(False, None, [(300, 80)], seconds=2), 50))

    def test_checker_drops_or_delays_an_alarm(self):
        self.assertIsNone(ar.checked(run(True, 100, [(100, 10), (120, 10)]), 50))
        self.assertEqual(ar.checked(run(False, 100, [(100, 10), (120, 90)]), 50), 140)
        self.assertEqual(ar.checked(run(False, 100, [(100, None)]), 50), 100)      # unreadable: keep

    def test_levels_come_from_development_only(self):
        runs = [run(False, 150, [(90, 95), (150, 70)]), run(True, 150, [(90, 20), (150, 30)])]
        check_level, monitor_level = ar.choose(runs)
        self.assertEqual(check_level, 35)        # lowest level that drops the false alarm, keeps the catch
        self.assertEqual(monitor_level, 0)       # one extra interruption is allowed
        found = ar.alarms(runs, "monitor", check_level, 90)
        self.assertEqual(found, [110, 150])

    def test_asking_shows_only_past_frames_and_resumes(self):
        label = {"fault": "none", "task_id": 0, "init_state_id": 1, "instruction": "move the bowl",
                 "success": False, "end_step": 130, "monitor": {"alarm_step": 75}}
        with tempfile.TemporaryDirectory() as tmp:
            folder, output = Path(tmp) / "in", Path(tmp) / "out"
            folder.mkdir()
            steps = np.arange(0, 130, 5)
            images = np.stack([np.full((8, 8, 3), s, dtype=np.uint8) for s in steps])
            np.savez(str(folder / (ar.run_name(label) + ".npz")), query_step=steps,
                     query_image=images, query_wrist_image=images)
            newest = []

            def ask(shown, prompt):
                newest.append(int(np.asarray(shown[-1])[0, 0, 0]))
                return '{"failure_chance": 40}'

            with mock.patch.object(ar.ld, "replay_folder", lambda f, m: [label]):
                ar.ask_runs(folder, {}, output, ask)
                ar.ask_runs(folder, {}, output, ask)
            self.assertEqual(newest, [60, 75, 90, 120])
            self.assertEqual(ar.read(output)[0]["detector_step"], 75)


if __name__ == "__main__":
    unittest.main()

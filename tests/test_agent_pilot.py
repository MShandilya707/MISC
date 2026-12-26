import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_pilot as ap


def make(folder, fault, success, index, end_step):
    name = "{}_task_00_init_{:03d}".format(fault, index)
    steps = np.arange(0, end_step, 5)
    images = np.stack([np.full((8, 8, 3), s % 256, dtype=np.uint8) for s in steps])
    np.savez(folder / (name + ".npz"), query_step=steps, query_image=images, query_wrist_image=images)
    (folder / (name + ".json")).write_text(json.dumps(
        {"fault": fault, "success": success, "end_step": end_step, "instruction": "move the bowl",
         "analysis_only": {"fault_step": None if fault == "none" else 50}}))


class PilotTests(unittest.TestCase):
    def test_only_past_frames_are_shown(self):
        steps = np.arange(0, 200, 5)
        images = steps.reshape(-1, 1)
        shown = ap.frames({"query_step": steps, "query_image": images, "query_wrist_image": images}, 100)
        self.assertEqual([int(x[0]) for x in shown], [0, 80, 100, 100])
        self.assertIsNone(ap.frames({"query_step": steps, "query_image": images,
                                     "query_wrist_image": images}, 300))

    def test_unreadable_replies_are_rejected(self):
        self.assertEqual(ap.parse('ok {"failure_chance": "70"} done')["failure_chance"], 70.0)
        self.assertIsNone(ap.parse("no idea"))
        self.assertIsNone(ap.parse('{"stage": "reaching"}'))

    def test_whole_pilot_with_a_stand_in_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, output = Path(tmp) / "in", Path(tmp) / "out"
            folder.mkdir()
            (folder / "settings.json").write_text("{}")
            index = 0
            for fault in ("none",) + ap.FAULTS:
                for success in (True, False):
                    for _ in range(4):
                        index += 1
                        make(folder, fault, success, index, 130 if success else 330)
            prompts = []

            def ask(images, prompt):
                prompts.append(prompt)
                return '{"failure_chance": 50, "target_place_moved": false}'

            results = ap.run(folder, output, ask)
            self.assertEqual(len({r["run"] for r in results}), 20)
            self.assertEqual(sum(r["step"] == 160 and not r["truth"]["failed"] for r in results), 0)
            # One prompt per step for every run, so nothing about outcome or fault is in it.
            self.assertEqual(len(set(prompts)), len(ap.STEPS))
            self.assertEqual(len(list(output.glob("*.png"))), len(results))
            self.assertIn("ranking=0.50", ap.summary(results)[0])


if __name__ == "__main__":
    unittest.main()

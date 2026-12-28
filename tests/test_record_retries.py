"""Records from the fake simulator used by the recovery test."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import record_retries as record
import recover_on_alarm as rec
import test_recover_on_alarm as recovery

set_goal_orientation = None


class RecordTests(unittest.TestCase):
    def run_case(self, threshold):
        written = {}
        made = []
        original = rec.main
        check, segment = rec.live_detect.Monitor.check, rec.branch.run_segment

        def recorded(argv):
            made.append(record.record_case(argv, "video.mp4", original,
                                           lambda path, frames, fps: written.update(frames=frames), np))

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rec, "main", recorded):
            recovery.RecoverTests().run_main(Path(tmp) / "run", threshold)
        self.assertIs(rec.live_detect.Monitor.check, check)      # hooks removed again
        self.assertIs(rec.branch.run_segment, segment)
        return made[0], written

    def test_video_has_shared_start_then_both_responses(self):
        made, written = self.run_case(0.4)
        self.assertTrue(made)
        # Checks at steps 0, 5, ..., 40, then carry on runs 40 to 480 plus the last frame.
        self.assertEqual(len(written["frames"]), 9 * record.BEFORE_REPEAT + 440 + 1)
        height, width, _ = written["frames"][0].shape
        self.assertEqual(width, 2 * height + 4)          # two camera views and a white gap

    def test_no_alarm_writes_nothing(self):
        made, written = self.run_case(0.9)
        self.assertFalse(made)
        self.assertEqual(written, {})

    def test_compare_reports_a_changed_outcome(self):
        case = {"alarm_step": 40, "responses": {n: {"success_480": False, "end_step": 480}
                                                for n in ("continue", "retry")}}
        self.assertEqual(record.compare(case, case), "same as the pilot")
        self.assertIn("DIFFERS", record.compare(dict(case, alarm_step=45), case))


if __name__ == "__main__":
    unittest.main()

"""Wording rule, and a run through the recovery test's fake simulator."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import recover_on_alarm as rec
import reword_on_alarm as reword
import test_recover_on_alarm as recovery

set_goal_orientation = None
ORIGINAL = "pick up the black bowl next to the ramekin and place it on the plate"
MARKS = {"plate": [0.5, 0, 0], "ramekin": [0, 0, 0], "cookie box": [0, 0.5, 0]}


def say(start, now, other):
    return reword.updated_instruction(ORIGINAL, np.array(start, float), np.array(now, float),
                                      np.array(other, float), MARKS, np)


class WordingTests(unittest.TestCase):
    def test_unmoved_bowl_keeps_its_description(self):
        self.assertEqual(say([0.1, 0, 0], [0.12, 0, 0], [0.5, 0.1, 0]), ORIGINAL)

    def test_moved_bowl_is_described_by_where_it_is_now(self):
        self.assertIn("next to the plate", say([0.1, 0, 0], [0.45, 0, 0], [0.05, 0, 0]))

    def test_ambiguous_or_far_from_everything_keeps_the_original(self):
        self.assertEqual(say([0.1, 0, 0], [0.45, 0, 0], [0.46, 0, 0]), ORIGINAL)   # both bowls there
        self.assertEqual(say([0.1, 0, 0], [1.0, 1.0, 0], [0, 0, 0]), ORIGINAL)


class RunTests(unittest.TestCase):
    def test_three_responses_and_the_new_words_are_recorded(self):
        here = (np.array([0.45, 0, 0]), np.array([0.0, 0, 0]), MARKS)
        start = (np.array([0.1, 0, 0]), here[1], MARKS)
        seen = iter([start, here])
        original = rec.main

        def still_then_moved(env, np):      # the plate is elsewhere once the run passes step 100
            return lambda: {"plate_1": np.array([0.2 if env.t > 100 else 0.0, 0, 0])}

        def as_reword(argv):
            original(argv, responses=reword.RESPONSES, make_queries=reword.make_queries,
                     report=reword.summarise, make_objects=still_then_moved)

        # Success comes late enough that the retry has to query the policy after returning.
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rec, "main", as_reword), \
                mock.patch.object(recovery, "SUCCESS_AT", 200), \
                mock.patch.object(reword, "positions", lambda env, np: next(seen)):
            out = Path(tmp) / "run"
            printed, saved = recovery.RecoverTests().run_main(out, 0.4)
            case = json.loads((out / (rec.det.case_name("none", 0, 28) + ".json")).read_text())
        self.assertEqual(sorted(case["responses"]), ["continue", "retry", "reworded"])
        self.assertEqual(saved, [(50, False)] * 3)
        self.assertTrue(case["changed"])
        self.assertIn("next to the plate", case["reworded_instruction"])
        row = reword.summarise([case])["changed"]
        self.assertEqual(row["reworded_330"], 1)
        # Carrying on runs long, so the plate ends up moved; the retries finish just after step 100.
        self.assertEqual(case["responses"]["continue"]["moved_m"], {"plate_1": 0.2})
        self.assertEqual(row["continue_disturbed"], 1)
        self.assertEqual(row["reworded_clean_330"], 1 - row["reworded_disturbed"])


if __name__ == "__main__":
    unittest.main()

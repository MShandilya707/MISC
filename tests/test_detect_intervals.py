import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_intervals as di


def data():
    runs = [{"task": t, "init": i, "fault": f, "failed": f == "nudge"}
            for t in range(4) for i in range(5) for f in ("none", "nudge")]
    timeout = {str(n): (240 if r["failed"] else None) for n, r in enumerate(runs)}
    model = {str(n): (180 if r["failed"] else None) for n, r in enumerate(runs)}
    return {"runs": runs, "alarms": {"starts | timeout | 0.05": timeout,
                                     "starts | logistic readings | 0.05": model}}


class IntervalTests(unittest.TestCase):
    def test_constant_lead_has_a_tight_range(self):
        s = di.compare(data(), samples=200)["starts", "logistic readings"]
        self.assertEqual(s["steps earlier"], (60.0, 60.0, 60.0))
        self.assertEqual(s["failures caught"], (0.0, 0.0, 0.0))
        self.assertEqual(s["tasks earlier"], (4, 4))

    def test_missed_failures_lower_the_caught_share(self):
        d = data()
        for n, run in enumerate(d["runs"]):
            if run["failed"] and run["task"] == 0:
                d["alarms"]["starts | logistic readings | 0.05"][str(n)] = None
        s = di.compare(d, by="task", samples=200)["starts", "logistic readings"]
        point, low, high = s["failures caught"]
        self.assertAlmostEqual(point, -0.25)
        self.assertLess(low, point)
        self.assertEqual(s["tasks earlier"], (3, 3))

    def test_no_alarm_is_not_read_as_step_zero(self):
        failed = np.array([True, True, False])
        self.assertEqual(list(di.measure(failed, np.array([100, np.nan, np.nan]))), [100, 0.5, 0])


if __name__ == "__main__":
    unittest.main()

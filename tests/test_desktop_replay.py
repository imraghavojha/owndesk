"""Exercise the independent reader against an archived successful job and damaged copies."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

LAB = Path(__file__).resolve().parents[1] / "bench/cloud-paired"
sys.path.insert(0, str(LAB))
import compare


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = LAB / "evidence/51914115289"
        cls.trials = {r["task"]: r for r in compare.load(source)
                      if r["event"] == "trial" and r["arm"] == "box" and r["ok"]}

    def test_false_success(self):
        for task, path, wrong in [
            ("unicode", ("files", "decoy", "observed"), "changed"),
            ("native", ("files", "draft", "observed"), "missing"),
            ("recovery", ("editor_exit",), False),
            ("form", ("download", "count"), 2),
            ("mixed", ("files", "dispatch", "observed"), ""),
            ("visit", ("site", "posts"), []),
            ("tools", ("site", "wrong_profile"), True),
        ]:
            with self.subTest(task=task):
                row = deepcopy(self.trials[task])
                target = row
                for name in path[:-1]:
                    target = target[name]
                target[path[-1]] = wrong
                with self.assertRaises(AssertionError):
                    compare.check_trial(row)

    def test_miss_costs_time(self):
        trials = [self.trials["native"], {"ok": False}]
        sample = compare.metrics([dict(wall_ms=1000, stop_ms=1000, cpu=dict(usage_usec=1800000))], trials)
        self.assertEqual(sample["rate"], 3600)
        self.assertEqual(sample["inclusive"], 1800)
        self.assertIsNone(sample["p95"])

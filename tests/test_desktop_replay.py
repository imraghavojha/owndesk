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

    def test_same_jobs_and_batches(self):
        a, b = dict(total=2, wall_ms=1000), dict(total=2, wall_ms=2000)
        result = compare.matched({"box": {1: a, 2: a}, "t3": {1: b, 3: b}},
                                 {"box": {1: 10, 2: 40, 3: 50, 4: 2}, "t3": {1: 30, 2: 40, 3: 45, 5: 6}})
        self.assertEqual(result, dict(mutual=3, faster=1, ties=1, delta_ms=0, clean_batches=1,
                                      clean_rates={"box": 7200, "t3": 3600}))
        empty = {"box": {}, "t3": {}}
        self.assertIsNone(compare.matched(empty, empty)["delta_ms"])

    def test_phase_gaps(self):
        left = dict(finish_ms=50, elapsed_ms=40, screen_ms=30, ready_ms=36, input_ms=37)
        right = dict(finish_ms=45, elapsed_ms=44, screen_ms=10, ready_ms=21, input_ms=30)
        gaps = compare.phase_gaps({"box": {1: left, 2: left}, "t3": {1: right}})
        self.assertEqual(gaps, dict(admission=9, screen=20, app=-5, input=-8, rest=-11, total=5))

    def test_miss_costs_time(self):
        trials = [self.trials["native"], {"ok": False}]
        sample = compare.metrics([dict(wall_ms=1000, stop_ms=1000, cpu=dict(usage_usec=1800000))], trials)
        self.assertEqual(sample["rate"], 3600)
        self.assertEqual(sample["inclusive"], 1800)
        self.assertIsNone(sample["p95"])

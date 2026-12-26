"""Evidence invariants, including negative controls for grading and rate calculation."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from analyze import distribution, paired_rates, plan_for, rate_summary
from audit import check_arm, check_limits, paired
from collect import RAW, read
from schedule import order


class Analysis(unittest.TestCase):
    def test_unattained(self):
        d = distribution("input", [6, 2, 4], 4)
        self.assertEqual(d["input_p50"], 4)
        self.assertEqual(d["input_p95"], 6)
        self.assertIsNone(d["input_p95_all"])
        self.assertEqual(d["input_n"], 3)
        self.assertIsNone(distribution("completion", [], 1)["completion_p50"])

    def test_concurrent_rate(self):
        batches = [dict(wall_ms=2000, total=4, passed=3, stop_ms=500, cpu={"usage_usec": 2000000}),
                   dict(wall_ms=1000, total=2, passed=1, stop_ms=500, cpu={"usage_usec": 1000000})]
        s = rate_summary(batches)
        self.assertEqual((s["attempts"], s["correct"], s["failed"]), (6, 4, 2))
        self.assertEqual((s["tasks_hour"], s["with_stop_hour"]), (4800, 3600))
        self.assertEqual(s["cpu_s_per_correct"], .75)
        self.assertEqual(s["busy_cores"], 1)
        queue = dict(wall_ms=1000, total=3, passed=3, task="queue", cpu={"usage_usec": 300000})
        q = rate_summary([queue])
        self.assertEqual(q["tasks_hour"], q["with_stop_hour"])

    def test_matched_vms(self):
        data = [dict(seed=i, correct=3, wall_s=i+1, turnover_s=i+2) for i in range(4)]
        self.assertRaises(ValueError, paired_rates, data, data[::-1], {})
        effect = paired_rates(data, [dict(r, correct=2) for r in data], {})
        self.assertEqual((effect["delta_pct"], effect["low"], effect["high"]), (50, 50, 50))
        self.assertEqual(effect["faster_vms"], 4)

    def test_combined_order(self):
        plan = plan_for("c570aae")
        sequence = [order(s, plan) for s in plan["seeds"]]
        final = plan_for("38160b0")
        self.assertTrue(final["noninteractive"] and final["openbox"])
        self.assertEqual(sequence, [order(s, final) for s in final["seeds"]])
        self.assertEqual(len(set(sequence)), 6)
        for arms in sequence:
            self.assertEqual(set(arms), {"box", "own", "t3"})

    def test_grid_and_corruption(self):
        manifest, job, files = next(read(RAW / "51904649021"))
        plan = plan_for(manifest["head"])
        paired(manifest, job, files, plan)
        limits = files["own"][0]["limits"]
        with self.assertRaises(ValueError):
            check_limits(files["host"][0], [limits, dict(limits, **{"memory.max": "1"})])
        for event in ("stop", "trial", "batch", "plan"):
            rows = list(files["own"])
            rows.pop(next(i for i, r in enumerate(rows) if r["event"] == event))
            with self.assertRaises(ValueError):
                check_arm("own", rows, job["seed"], "baseline")
        rows = deepcopy(files["own"])
        next(r for r in rows if r["event"] == "trial" and r["task"] == "visit")["site"]["posts"].pop()
        with self.assertRaises(ValueError):
            check_arm("own", rows, job["seed"], "baseline")
        with TemporaryDirectory() as d:
            dest = Path(d)
            root = RAW / "51902784732"
            (dest / "manifest.json").write_bytes((root / "manifest.json").read_bytes())
            bad = next(root.glob("*.gz"))
            import gzip
            (dest / bad.name).write_bytes(gzip.compress(b'{}\n'))
            with self.assertRaisesRegex(ValueError, "damaged evidence"):
                list(read(dest))


if __name__ == "__main__":
    unittest.main()

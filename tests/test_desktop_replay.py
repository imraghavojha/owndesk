"""Exercise the independent reader against an archived successful job and damaged copies."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

LAB = Path(__file__).resolve().parents[1] / "bench/cloud-paired"
SAMPLE = LAB / "evidence/51914826648"
sys.path.insert(0, str(LAB))
import compare
import score


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trials = {r["task"]: r for r in compare.load(SAMPLE)
                      if r["event"] == "trial" and r["arm"] == "box" and r["ok"]}

    def test_false_success(self):
        for task, path, wrong in [
            ("unicode", ("files", "decoy", "observed"), "changed"),
            ("native", ("files", "draft", "observed"), "missing"),
            ("recovery", ("editor_exit",), False),
            ("form", ("download", "count"), 2),
            ("mixed", ("files", "dispatch", "observed"), ""),
            ("mixed", ("site", "copies"), []),
            ("form", ("site", "first"), []),
            ("form", ("site", "posts", 0, "sha256"), "0" * 64),
            ("form", ("input_ms",), -1),
            ("idle", ("display",), ""),
            ("idle", ("calls",), []),
            ("visit", ("site", "remembered"), None),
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

    def test_receipts_need_correct_text_and_a_new_frame(self):
        ticket = compare.Ticket(77, "gtk", 1, 0)
        receipts = [dict(ms=10, color=compare.color(ticket.tag, data), observed=compare.digest(data))
                    for _, data in compare.receipts(ticket)]
        ops = ["initialize", "notifications/initialized", "tools/list", "python.private",
               "python.fields", "python.frame", "python.pointer"] + ["python.submit", "python.frame"] * 3
        row = dict(task="gtk", arm="box", seed=77, n=1, i=0, tag=ticket.tag, ok=True, display=":21",
                   admit_ms=0, connect_ms=2, screen_ms=3, ready_ms=6, input_ms=7, elapsed_ms=40, finish_ms=41,
                   receipts=receipts, calls=[dict(op=op, ms=.1) for op in ops])
        compare.check_trial(row)
        for field in ("color", "observed"):
            stale = [*receipts[:2], receipts[2] | {field: receipts[0][field]}]
            with self.subTest(field=field), self.assertRaises(AssertionError):
                compare.check_trial(row | dict(receipts=stale))
        with self.assertRaises(AssertionError):
            compare.check_trial(row | dict(calls=row["calls"][:-1]))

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

    def test_missing_stop_invalidates_archive(self):
        read = compare.read

        def damaged(path):
            data = read(path)
            if path.name == "box.jsonl":
                data.remove(next(r for r in data if r["event"] == "stop" and r["task"] == "native"))
            return data

        with patch.object(compare, "read", damaged), self.assertRaises(AssertionError):
            compare.load(SAMPLE)

    def test_only_matched_jobs_with_equal_host_weight(self):
        left = {(1, 0): 10, (1, 1): 10, (2, 0): 40, (3, 0): 2}
        right = {(1, 0): 20, (1, 1): 20, (2, 0): 20, (4, 0): 50}
        self.assertEqual(score.paired(left, right), 1.25)
        self.assertIsNone(score.paired(left, {}))

    def test_no_win_from_missing_memory_failed_cleanup_or_pooled_results(self):
        clean = dict(errors=0, stop_errors=0)
        result = dict(box=clean, t3=clean, elapsed=.8, through_stop=.8, cpu=.8, pss=.99, hosts=6, pss_pairs=3)
        self.assertTrue(score.meets(result, .8))
        for change in (dict(through_stop=.81), dict(elapsed=None), dict(pss=None), dict(pss=1), dict(pss_pairs=2),
                       dict(cpu=.81), dict(cpu=None), dict(box=dict(clean, stop_errors=1)), dict(box=dict(clean, errors=1))):
            self.assertFalse(score.meets(result | change, .8))

    def test_install_requires_both_component_sizes(self):
        own = dict(event="component", arm="box", bytes=42)
        other = dict(event="component", arm="t3", bytes=43)
        self.assertTrue(score.smaller_install([own, other]))
        self.assertFalse(score.smaller_install([own]))
        self.assertFalse(score.smaller_install([other]))
        self.assertFalse(score.smaller_install([own, dict(other, bytes=42)]))

    def test_admission_verifies_files_and_all_three_stops(self):
        rows = compare.load(SAMPLE)
        group = [r for r in rows if r.get("task") == "admission" and r["arm"] == "box" and r["seed"] == rows[0]["seed"]]
        compare.check_admission(group)
        self.assertFalse(score.admission_errors(group))
        stop = next(r for r in group if r["event"] == "stop")
        stop["error"] = "stop"
        self.assertEqual(score.admission_errors(group), 1)
        with self.assertRaises(AssertionError):
            compare.check_admission([r for r in group if r is not stop])
        next(r for r in group if r["event"] == "admission")["files"]["untouched"]["observed"] = ""
        with self.assertRaises(AssertionError):
            compare.check_admission(group)

    def test_live_interactions_require_foreground_and_reconnect(self):
        ops = ["initialize", "python.private"] + ["python.frame", "python.pointer"] * 3
        row = dict(task="clicks", ms=100, resume_ms=5, hits=["targets"], cpu=dict(usage_usec=1),
                   calls=[dict(op=op, ms=1) for op in ops * 2],
                   clicks=[dict(ms=8, frame_ms=5) for _ in range(6)],
                   posts=[[i, True, True, True, True] for i in range(6)])
        self.assertEqual(score.live_times(row)["click"], [8] * 6)
        for change in (dict(calls=row["calls"][:8]), dict(hits=["targets", "targets"]), dict(resume_ms=0)):
            with self.assertRaises(AssertionError):
                score.live_times(row | change)
        row["posts"][3][3] = False
        with self.assertRaises(AssertionError):
            score.live_times(row)

    def test_every_edit_must_reach_disk(self):
        drafts = score.Ticket(19, "drafts", 1, 0).drafts()
        row = dict(task="edits", seed=19, ms=100, cpu=dict(usage_usec=10), files={},
                   edits=[5] * len(drafts), calls=[dict(op="python.revise", ms=1)] * len(drafts))
        for i, text in enumerate(drafts):
            digest = score.digest(text.encode())
            row["files"][str(i)] = dict(expected=digest, observed=digest)
        self.assertEqual(score.live_times(row)["repeat"], row["edits"][1:])
        row["files"]["1"] = row["files"]["0"]
        with self.assertRaises(AssertionError):
            score.live_times(row)

    def test_drag_needs_one_trusted_drop_of_the_right_card(self):
        card = [score.Ticket(19, "drag", 1, 0).item, True, True, True]
        row = dict(task="drag", seed=19, ms=200, scroll_ms=25, drop_ms=80, hits=["inbox"],
                   cpu=dict(usage_usec=10), calls=[dict(op=op, ms=1) for op in ("wheel", "drag")],
                   posts=[["shown", True], ["end", True, [card]]])
        self.assertEqual(score.live_times(row)["drop"], [80])
        for drops in ([], [card, card], [["wrong", True, True, True]], [[card[0], False, True, True]]):
            row["posts"][1][2] = drops
            with self.assertRaises(AssertionError):
                score.live_times(row)

"""Offline specification tests. Never counted as installed desktop work."""
import ast
import copy
import itertools
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import urllib.request

from audit import post_digest, regrade
import diagnostic
from schedule import order
from site_fixture import Site, Ticket, digest


class Tests(unittest.TestCase):
    def test_balance(self):
        for arms in (("own", "t3"), ("own", "t3", "opt")):
            orders = sorted(itertools.permutations(arms))
            for start in range(6):
                seeds = list(range(start, start + len(orders)))
                plan = dict(seeds=seeds, suite="test", candidate=("opt" in arms))
                self.assertEqual(orders, sorted(order(i, plan) for i in seeds))

    def test_historical_action(self):
        # Load just the pure stimulus generators, without importing the SDK or the test client.
        old = Path(__file__).resolve().parents[2] / "tests/verify/bench.py"
        ns = {"rgb": lambda s: tuple(bytes.fromhex(s)), "quote": diagnostic.quote}
        for node in ast.parse(old.read_text()).body:
            if isinstance(node, ast.FunctionDef) and node.name in {"web", "marker", "first_code", "wait_for_color"}:
                exec(ast.unparse(node), ns)
        for color in diagnostic.COLORS:
            self.assertEqual(ns["first_code"]("chrome", color, None), diagnostic.start_code(color, False))
            for parity in (True, False):
                self.assertEqual(ns["wait_for_color"](color, parity), diagnostic.ack_code(color, parity))

    def test_download_observe_then_count(self):
        from tasks import download
        from metrics import Failure
        ticket = Ticket(17202, "form", 4, 0)
        ticket.downloads = 1
        with TemporaryDirectory() as home, patch("tasks.HOME", Path(home)):
            folder = Path(home, "Downloads")
            folder.mkdir()
            path = folder / (ticket.tag + ".csv")
            # Simulate the atomic rename immediately before the first file
            # inspection. An earlier directory scan would have found zero.
            real_is_file = Path.is_file

            def arrives(file):
                if file == path and not file.exists():
                    file.write_bytes(ticket.csv)
                return real_is_file(file)

            row = {}
            with patch.object(Path, "is_file", arrives):
                download(SimpleNamespace(t3=True), ticket, row)
            self.assertEqual(row["download"]["count"], 1)
            (folder / (ticket.tag + " (1).csv")).write_bytes(ticket.csv)
            with self.assertRaisesRegex(Failure, "duplicate-download"):
                download(SimpleNamespace(t3=True), ticket, {})

    def test_diagnostic_attaches_without_another_input(self):
        from client import Desktop, token

        d = Desktop("own", "diag-thread", 4, [])
        with TemporaryDirectory() as folder, patch("client.Path", return_value=Path(folder)):
            (Path(folder) / "display").write_text(":26\nunix:path=synthetic\n")

            def read(*args):
                self.assertEqual(args, ("xdotool", "getactivewindow", "getwindowname"))
                self.assertEqual(d.display, ":26")
                self.assertEqual(d.xauth, str(Path(folder) / "Xauthority"))
                self.assertEqual(d.desk, token("diag-thread"))
                return "Bench - Google Chrome"

            d.read = read
            self.assertEqual(diagnostic.foreground(d), dict(window=True, chrome=True, bench=True))
            self.assertEqual(d.calls, [])

    def test_order(self):
        t = Ticket(17, "form", 1, 0)
        with Site() as site:
            try:
                url = site.url(t, "form")
                with urllib.request.urlopen(url, timeout=2) as page:
                    self.assertIn(b"<form", page.read())
                bad = urllib.request.Request(url.replace("/form", "/order"), data=b"item=wrong")
                with self.assertRaises(urllib.error.HTTPError) as result:
                    urllib.request.urlopen(bad, timeout=2)
                self.assertEqual(result.exception.code, 422)
                self.assertFalse(t.posts[0]["exact"])
                self.assertFalse(t.downloads)
            finally:
                site.shutdown()

    def test_forged_or_duplicate(self):
        t = Ticket(17, "form", 1, 0)
        payload = post_digest(dict(item=t.item, qty=t.qty, priority="yes"))
        proof = dict(observed=digest(t.csv), expected=digest(t.csv), bytes=len(t.csv), count=1)
        site = dict(hits=["form", "download"], ready=["form", "receipt"], downloads=1, first=["form"],
                    wrong_profile=False, untrusted=0, posts=[dict(action="order", exact=True, sha256=payload)])
        calls = [{"op": k} for k in ("initialize", "notifications/initialized", "tools/list", "python.private",
                                     "python.web", "python.first", "python.submit", "python.download")]
        base = dict(arm="own", seed=17, tag=t.tag, n=1, i=0, task="form", calls=calls, ok=True,
                    admit_ms=0, screen_ms=1, connect_ms=.5, ready_ms=2, input_ms=3,
                    elapsed_ms=4, finish_ms=4, site=site, download=proof)
        regrade(base)
        with self.assertRaisesRegex(ValueError, "clock order"):
            regrade(dict(base, admit_ms=10))
        with self.assertRaisesRegex(ValueError, "clock order"):
            regrade(dict(base, elapsed_ms=10))
        for key, value in (("site.downloads", 2), ("site.untrusted", 1), ("site.first", []),
                           ("site.wrong_profile", True), ("site.posts", site["posts"] * 2),
                           ("download.observed", digest(t.csv[:-1])), ("download.bytes", 0)):
            changed = copy.deepcopy(base)
            parent, name = key.split(".")
            changed[parent][name] = value
            with self.assertRaises(ValueError):
                regrade(changed)

    def test_visit_is_outcome_based(self):
        for known in (True, False):
            t = Ticket(17, "return", 4, 3)
            self.assertEqual(t.accept("join", f"member={t.tag}".encode(), "")[0], 200)
            cookie = t.tag if known else ""
            _, page, _ = t.get("visit", cookie)
            self.assertEqual(t.remembered, known)
            self.assertIn("resume" if known else "identify", page)
            self.assertNotIn("confirm", [p["action"] for p in t.posts])
            data = ("" if known else f"member={t.tag}&") + f"qty={t.qty}"
            self.assertEqual(t.accept("confirm", data.encode(), cookie)[0], 200)
        t.get("visit", "another-profile")
        self.assertTrue(t.wrong_profile)

    def test_trusted_only(self):
        t = Ticket(17, "form", 1, 0)
        for flag in [False, True]:
            t.accept("input", json.dumps(dict(stage="form", trusted=flag, value=t.item)).encode(), "")
            self.assertEqual("form" in t.first, flag)
        self.assertEqual(t.untrusted, 1)


    def test_review_requires_outcome_and_click(self):
        from review_site import Board
        from urllib.parse import urlencode
        board = Board(23, 4, 2)
        board.get("review", "")
        for step, index in [("ready", 0), ("input", 0), ("ready", 1)]:
            board.accept(step, json.dumps(dict(row=index, trusted=True, focused=True,
                                              value=board.skus[0])).encode(), "")
        self.assertFalse(board.matches(0))
        data = urlencode(board.fields(0)).encode()
        self.assertEqual(board.accept("submit", data, "")[0], 200)
        self.assertFalse(board.matches(0))
        click = dict(row=0, trusted=True, focused=True, route=board.route(0))
        board.accept("clicked", json.dumps(click).encode(), "")
        self.assertTrue(board.matches(0))
        self.assertEqual(board.accept("submit", data, "")[0], 422)
        self.assertFalse(board.matches(0))

    def test_review_visual_reader(self):
        try:
            from PIL import Image
        except ModuleNotFoundError:
            self.skipTest("visual reader needs Pillow on the test VM")
        from review import locate
        from review_site import accent, BUTTONS, BADGES
        f = Image.new("RGB", (560, 400), "white")
        f.paste("#" + accent(3), (10, 20, 233, 29))
        f.paste("#" + BADGES["ship"], (10, 100, 130, 135))
        f.paste("#" + BUTTONS["hold"], (10, 200, 210, 262))
        self.assertIsNone(locate(f, 3))
        f.paste("#" + BUTTONS["ship"], (224, 200, 424, 262))
        self.assertIsNone(locate(f, 2))
        self.assertEqual(locate(f, 3)["x"], 324)
        f.paste("#" + BADGES["hold"], (10, 100, 130, 135))
        self.assertEqual(locate(f, 3)["x"], 110)


if __name__ == "__main__":
    unittest.main()

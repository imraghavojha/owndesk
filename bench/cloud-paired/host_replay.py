"""Small serial acceptance check on the selected local installation. Never use account data."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lib"))
sys.path.insert(0, str(HERE))
from client import CLI, ROOT, Desktop
from metrics import Failure, milliseconds, now
from schedule import PLAN
from site_fixture import Site, Ticket
from smoke import Synthetic, RUNTIME
from tasks import file_grade, work

EDITOR = """
import sys, tkinter as tk
from pathlib import Path
root = tk.Tk()
root.title(sys.argv[1])
entry = tk.Text(root)
entry.pack()
entry.focus_set()
def save(event):
    Path(sys.argv[2]).write_text(entry.get("1.0", "end-1c"))
    return "break"
root.bind("<Control-s>", save)
root.mainloop()
"""


class LocalDesktop(Desktop):
    temporary = False

    def open_url(self, url):
        if self.temporary:
            self.python(f"launch('chrome-temp', {url!r}, wait=0)", "temporary")
        else:
            super().open_url(url)


def replay(task, seed, site):
    test = Synthetic(Path.home(), RUNTIME)
    if not test.linked(ROOT):
        raise RuntimeError("Selected service is not linked.")
    row = dict(task=task, seed=seed, release=ROOT.resolve().name, native_keys=PLAN["native_keys"], calls=[])
    if args.compare_profiles:
        row["temporary"] = LocalDesktop.temporary
        row["io_pressure"] = Path("/proc/pressure/io").read_text().splitlines()
    desk = LocalDesktop("box", test.key, 1, row["calls"])
    desk.env = test.env.copy()
    ticket = Ticket(seed, task, 1, 0)
    attempted = False
    try:
        test.reserve()
        # Older installations lack the non-evicting smoke guard. Run alone.
        result = subprocess.check_output([CLI, "list"], env=test.env, timeout=5)
        if result.strip() not in (b"", b"No agent desktops running."):
            raise RuntimeError("Run only on an empty desktop pool.")
        attempted = True
        t = now()
        desk.start()
        desk.screen()
        row["screen_ms"] = milliseconds(t)
        if task == "profiles":
            url = site.url(ticket, "form")
            result = desk.python(f"""
a = browser()
a.goto({url!r})
a.evaluate("localStorage.marker = 'persistent'")
b = browser(temporary=True)
b.goto({url!r})
assert b.evaluate("localStorage.marker") is None
b.evaluate("localStorage.marker = 'temporary'")
assert browser().evaluate("localStorage.marker") == 'persistent'
assert browser(temporary=True).evaluate("localStorage.marker") == 'temporary'
log("isolated")
""", "switch")
            if "isolated" not in result or not (test.folder / "temporary-chrome").is_dir():
                raise RuntimeError("Unexpected profile state")
        elif task == "form":
            work(desk, ticket, row, site, t)
            csv = test.downloads / f"{ticket.tag}.csv"
            if not csv.is_symlink() and csv.read_bytes() == ticket.csv:
                csv.unlink()
        else:
            path = test.state / "note.txt"
            argv = ["/usr/bin/python3", "-IB", "-c", EDITOR, ticket.tag, str(path)]
            if args.wait_window:
                output = desk.python(f"log(launch(*{argv!r}))", "wait-editor")
                if ticket.tag not in output or "No new app window" in output:
                    raise RuntimeError("Missing mapped editor window")
            else:
                desk.python(f"launch(*{argv!r}, wait=0)", "editor")
            desk.focus(ticket.tag)
            row["ready_ms"] = milliseconds(t)
            desk.keys((ticket.item,), "ctrl+s", stage="draft")
            file_grade(row, "draft", path, ticket.item)
            row["input_ms"] = milliseconds(t)
            desk.keys("ctrl+End", "Return", (ticket.qty,), "ctrl+s", stage="finish")
            file_grade(row, "note", path, ticket.item + "\n" + ticket.qty)
        row["finish_ms"] = milliseconds(t)
        row["openbox"] = (test.folder / "openbox").is_file()
    except Failure as exc:
        if not args.compare_profiles:
            raise
        # Keep misses in the denominator without publishing client payloads.
        row["error"] = str(exc) if str(exc) in ("page-form", "input-form", "download", "page-receipt") else "failure"
    finally:
        try:
            desk.stop()
        finally:
            if not test.cleanup(CLI, attempted):
                raise RuntimeError("Smoke cleanup failed.")
    row["total_ms"] = milliseconds(t)
    print(json.dumps(row), flush=True)
    return "error" not in row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-keys", action="store_true")
    parser.add_argument("--temporary", action="store_true", help="run the CSV task on a blank runtime profile")
    parser.add_argument("--profiles", action="store_true", help="verify two browser profiles on one desktop")
    parser.add_argument("--wait-window", action="store_true", help="exercise launch with the default wait")
    parser.add_argument("--seed", type=int, default=71)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--compare-profiles", action="store_true",
                        help="alternate fresh persistent and temporary browser forms on an empty pool")
    args = parser.parse_args()
    if args.compare_profiles and (args.profiles or args.temporary or args.wait_window or args.rounds < 2
                                  or args.rounds % 2):
        parser.error("--compare-profiles requires an even number of rounds and no other replay mode")
    passed = True
    LocalDesktop.temporary = args.temporary
    PLAN["native_keys"] = args.native_keys
    site = Site()
    try:
        for seed in range(args.seed, args.seed + args.rounds):
            if args.compare_profiles:
                for temporary in ((False, True) if seed % 2 else (True, False)):
                    LocalDesktop.temporary = temporary
                    passed &= replay("form", seed, site)
                continue
            tasks = ("profiles",) if args.profiles else ("form",) if args.temporary else ("editor", "form")
            for task in tasks:
                replay(task, seed, site)
    finally:
        site.shutdown()
        site.server_close()
    sys.exit(0 if passed else 1)

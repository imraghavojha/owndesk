"""Exercise two agent click paths in a fresh, isolated Chrome tab on a linked host."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from host_replay import CLI, ROOT, RUNTIME, Desktop, Synthetic, Site, Ticket, PLAN, work
from metrics import milliseconds, now

# A conspicuous solid rectangle lets the OS driver target real screen
# coordinates, including any browser decorations, without a guessed offset.
SETUP = """
import time
p = browser()
p.set_content('''<title>Click check</title>
<button style="position:fixed;top:40%;left:40%;width:20%;height:20%;
background:rgb(21,173,165);border:none" aria-label="record"></button>
<script>
window.events = [];
document.querySelector('button').onclick = e => events.push(
    [e.isTrusted,document.hasFocus(),document.visibilityState]);
</script>''')
p.bring_to_front()
target = p.get_by_role("button", name="record")
target.wait_for(state="visible")
gui = pyautogui
def locate():
    for attempt in range(30):
        shot = gui.screenshot().convert("RGB")
        points = [(x,y) for y in range(0,shot.height,8) for x in range(0,shot.width,8)
                  if shot.getpixel((x,y)) == (21,173,165)]
        if len(points) > 50:
            return tuple(round(sum(axis)/len(axis)) for axis in zip(*points))
        time.sleep(.05)
    raise RuntimeError("Button did not render on the desktop")
point = locate()
"""

CHECK = """
p.wait_for_function("n => events.length >= n", arg=expected, timeout=2500)
events = p.evaluate("events")
assert len(events) == expected and events[-1] == [True,True,"visible"], events
log("confirmed",len(events))
"""


@contextmanager
def private_desktop(barrier=None):
    test = Synthetic(Path.home(), RUNTIME)
    if not test.linked(ROOT):
        raise RuntimeError("Selected service is not linked.")
    desk = Desktop("box", test.key, 1, [])
    desk.env = test.env.copy()
    attempted = False
    try:
        test.reserve()
        if subprocess.check_output([CLI, "list"], env=test.env, timeout=5).strip() not in (
                b"", b"No agent desktops running."):
            raise RuntimeError("Run only on an empty desktop pool.")
        if barrier is not None:
            barrier.wait(timeout=10)
        attempted = True
        start = now()
        desk.start()
        desk.screen()
        yield test, desk, start
    finally:
        try:
            desk.stop()
        finally:
            if not test.cleanup(CLI, attempted):
                raise RuntimeError("Smoke cleanup failed.")


def remove_csv(test, ticket):
    csv = test.downloads / f"{ticket.tag}.csv"
    if csv.is_symlink() or csv.read_bytes() != ticket.csv:
        raise RuntimeError("Unexpected download")
    csv.unlink()


def orders(seed, task, site):
    """Measure a single agent continuing work on its existing desktop."""
    records = []
    with private_desktop() as (test, desk, start):
        for i in range(5):
            if i:
                start = now()
            ticket = Ticket(seed, task, 1, i)
            row = dict(task=task, seed=seed, i=i)
            work(desk, ticket, row, site, start)
            row.update(finish_ms=milliseconds(start), site=ticket.grade())
            remove_csv(test, ticket)
            records.append(row)
    return dict(release=ROOT.resolve().name, block=seed, orders=records)


def parallel_orders(seed, site):
    """Replay the four-client VM form batch on an empty installed pool."""
    from threading import Barrier
    pool = json.loads(subprocess.check_output([CLI, "monitor", "--json"], timeout=10))
    if not pool["ok"] or pool["queue"]["capacity"] < 4 or pool["queue"]["waiting"]:
        raise RuntimeError("Need four available desktops and no waiters")
    barrier = Barrier(4)

    def submit(i):
        ticket = Ticket(seed, "form", 4, i)
        row = dict(task="form", seed=seed, n=4, i=i, release=ROOT.resolve().name)
        with private_desktop(barrier) as (test, desk, start):
            work(desk, ticket, row, site, start)
            row.update(finish_ms=milliseconds(start), site=ticket.grade())
            remove_csv(test, ticket)
        return row

    with ThreadPoolExecutor(max_workers=4) as executor:
        return list(executor.map(submit, range(4)))


def replay(seed):
    records = []
    with private_desktop() as (_, desk, start):
        desk.python(SETUP, "setup")
        cold = milliseconds(start)
        for i in range(20):
            if i == 10:
                # Switch away, then have the public helper restore its previous tab.
                desk.python("other=p.context.new_page(); other.bring_to_front(); "
                            "assert browser() is p; point=locate()", "restore")
            mode = "pointer" if (seed + i) % 2 else "locator"
            action = "gui.click(*point)" if mode == "pointer" else "target.click(timeout=2500)"
            start = now()
            text = desk.python(f"expected={i+1}\n{action}\n" + CHECK, mode)
            elapsed = milliseconds(start)
            if f"confirmed {i+1}" not in text.splitlines():
                raise RuntimeError("No exact confirmation")
            records.append(dict(mode=mode, count=i+1, ms=elapsed))
        desk.python("p.wait_for_timeout(250); assert p.evaluate('events.length') == 20", "check")
    return dict(release=ROOT.resolve().name, block=seed, cold_ms=cold, clicks=records)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--parallel-orders", type=int, metavar="SEED")
    options.add_argument("--orders", action="store_true", help="compare the first and next four orders per session")
    args = parser.parse_args()
    if args.orders or args.parallel_orders is not None:
        PLAN["native_keys"] = True
        site = Site()
        try:
            if args.orders:
                rows = [orders(i, task, site) for i in (111, 112)
                        for task in (("form", "tools") if i % 2 else ("tools", "form"))]
            else:
                rows = parallel_orders(args.parallel_orders, site)
        finally:
            site.shutdown()
            site.server_close()
    else:
        rows = [replay(i) for i in range(2)]
    for row in rows:
        print(json.dumps(row))

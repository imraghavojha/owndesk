"""Continuous use and thread resume, isolated from the fresh-session campaign."""
import base64
from io import BytesIO
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from client import Desktop, until
from metrics import counters, limits, milliseconds, now, require, snapshot, spent
from run import reason
from site_fixture import Site, Ticket
from tasks import work


def orders(desk, site, row):
    # Same browser profile, fresh products and exact downloads.
    row["orders"] = []
    for i in range(5):
        ticket = Ticket(row["seed"], "orders", 1, i)
        trial = dict(task="form", tag=ticket.tag)
        row["orders"].append(trial)
        start = now()
        try:
            work(desk, ticket, trial, site, start)
        finally:
            trial.update(ms=milliseconds(start), site=ticket.grade())


def targets(seed):
    r = random.Random(f"targets:{seed}")
    return [(x, y, (31 + 23 * i, 177, 125)) for i, (x, y) in enumerate(
        r.sample([(x, y) for x in (12, 38, 65) for y in (16, 56)], 6))]


class Board(Ticket):
    def page(self, stage):
        return f"""<!doctype html><title>Targets {self.tag}</title>
        <button style="position:fixed;width:100px;height:72px;border:none"></button>
        <script>
        const steps={json.dumps(self.targets)}, b=document.querySelector('button');
        let i=0;
        function draw() {{
          if (i===steps.length) {{ b.remove(); return; }}
          const [x,y,c]=steps[i];
          Object.assign(b.style,{{left:x+'%',top:y+'%',background:'rgb('+c+')'}});
        }}
        draw();
        addEventListener('click',e=>{{
          navigator.sendBeacon('hit',JSON.stringify([i,e.isTrusted,e.target===b,document.hasFocus(),!document.hidden]));
          i++; draw();
        }});
        </script>"""

    def accept(self, step, data, cookie):
        if step != "hit":
            return 404, "", {}
        with self.lock:
            self.posts.append(json.loads(data))
        return 204, "", {}


def locate(desk, color):
    # Derive coordinates solely from the public screenshot, including decorations.
    from PIL import Image
    parts = (desk.tool("screenshot", "frame") if desk.t3 else
             desk.tool("python", "frame", code="view(0)"))
    part, = [p for p in parts if p["type"] == "image"]
    with Image.open(BytesIO(base64.b64decode(part["data"], validate=True))) as frame:
        require(frame.format == "PNG", "frame-format")
        small = frame.convert("RGB").resize((frame.width // 8, frame.height // 8), Image.Resampling.NEAREST)
        points = [(x, y) for y in range(small.height) for x in range(small.width)
                  if small.getpixel((x, y)) == color]
        if len(points) > 50:
            return tuple(round(8 * sum(axis) / len(axis) + 4) for axis in zip(*points))


def reconnect(desk, row):
    display = desk.display
    window = desk.read("xdotool", "getactivewindow").strip()
    start = now()
    desk.disconnect()
    if desk.t3:
        waiting = Path("/tmp/t3os-spaces/by-key", f"{desk.thread}.{desk.desk}")
        until(waiting.is_file, "thread-retention")
    desk.start()
    desk.screen()
    require(desk.display == display and window and desk.read("xdotool", "getactivewindow").strip() == window,
            "changed-window")
    row["resume_ms"] = milliseconds(start)


def clicks(desk, site, row):
    board = Board(row["seed"], "clicks", 1, 0)
    board.targets = targets(row["seed"])
    desk.open_url(site.url(board, "targets"))
    desk.focus("Targets " + board.tag)
    row["clicks"] = []
    try:
        for i, (_, _, color) in enumerate(board.targets):
            if i == 3:
                reconnect(desk, row)
            start = now()
            x, y = until(lambda: locate(desk, color), "target-not-visible")
            frame_ms = milliseconds(start)
            if desk.t3:
                desk.text("click", "pointer", x=x, y=y)
            else:
                desk.python(f"pyautogui.click({x}, {y})", "pointer")
            until(lambda: len(board.posts) > i, "click-missed")
            require(board.posts[i] == [i, True, True, True, True], "wrong-click")
            row["clicks"].append(dict(frame_ms=frame_ms, ms=milliseconds(start)))
        require(len(board.posts) == 6 and board.hits == ["targets"], "reloaded-or-duplicate")
    finally:
        row["hits"], row["posts"] = board.hits, board.posts


def exercise(arm, seed, task, site):
    row = dict(arm=arm, seed=seed, task=task.__name__, calls=[])
    desk = Desktop(arm, f"lab-{seed}-{task.__name__}", 1, row["calls"], keyed=task is clicks)
    cpu, start = counters(), now()
    try:
        desk.start()
        desk.screen()
        task(desk, site, row)
    except Exception as exc:
        row["error"] = reason(exc)
    finally:
        row.update(ms=milliseconds(start), cpu=spent(cpu))
        try:
            row["snapshot"] = snapshot()
        except Exception as exc:
            row["sample_error"] = reason(exc)
        try:
            desk.stop()
        except Exception as exc:
            row["stop_error"] = reason(exc)
        print(json.dumps(row, separators=(",", ":")), flush=True)
    return not any(k in row for k in ("error", "stop_error", "sample_error"))


if __name__ == "__main__":
    arm, seed = sys.argv[1:]
    limits(arm)
    with Site() as site:
        try:
            passed = [exercise(arm, int(seed), task, site) for task in (orders, clicks)]
        finally:
            site.shutdown()
    sys.exit(0 if all(passed) else 1)

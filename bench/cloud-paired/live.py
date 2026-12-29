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
from schedule import PLAN
from site_fixture import Site, Ticket
from tasks import file_grade, work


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


def edits(desk, site, row):
    # Verify every replacement on disk before overwriting it.
    ticket = Ticket(row["seed"], "drafts", 1, 0)
    path = Path.home() / f"{ticket.tag}-note.txt"
    path.touch(exist_ok=False)
    row["edits"] = []
    desk.launch(path)
    for i, text in enumerate(ticket.drafts()):
        start = now()
        desk.focus(path.name)
        desk.keys("ctrl+a", (text,), "ctrl+s", stage="revise")
        file_grade(row, str(i), path, text)
        row["edits"].append(milliseconds(start))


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


class Dispatch(Board):
    def page(self, stage):
        rng = random.Random(self.tag)
        return f"""<!doctype html><title>Dispatch {self.tag}</title>
        <style>
        #orders {{position:fixed;left:12%;top:25%;width:160px;height:140px;overflow:auto}}
        #slot {{position:fixed;left:{rng.randrange(51,75)}%;top:{rng.randrange(14,64)}%;
                width:116px;height:86px;background:rgb(98,61,172)}}
        </style>
        <div id=orders><div style="height:210px;background:rgb(138,177,43)">Orders</div>
        <div draggable=true id=card style="height:108px;background:rgb(51,181,121)">{self.item}</div></div>
        <div id=slot>Dispatch</div>
        <script>
        const send=(...args)=>navigator.sendBeacon('hit',JSON.stringify(args));
        let wheel=false, shown=false, started=false, drops=[];
        orders.onwheel=e=>{{wheel ||= e.isTrusted && e.deltaY>0}};
        orders.onscroll=e=>{{
          if (!shown && orders.scrollTop+orders.clientHeight>=orders.scrollHeight-1) {{
            shown=true; send('shown',wheel && e.isTrusted);
          }}
        }};
        card.ondragstart=e=>{{started=e.isTrusted; e.dataTransfer.setData('text/plain',card.textContent)}};
        slot.ondragover=e=>e.preventDefault();
        slot.ondrop=e=>{{
          e.preventDefault();
          drops.push([e.dataTransfer.getData('text/plain'),e.isTrusted,document.hasFocus(),!document.hidden]);
        }};
        card.ondragend=e=>send('end',started && e.isTrusted,drops);
        </script>"""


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


def drag(desk, site, row):
    board = Dispatch(row["seed"], "drag", 1, 0)
    desk.open_url(site.url(board, "inbox"))
    desk.focus("Dispatch " + board.tag)
    try:
        x, y = until(lambda: locate(desk, (138, 177, 43)), "missing-list")
        start = now()
        if desk.t3:
            desk.text("scroll", "wheel", x=x, y=y, direction="down", amount=3)
        else:
            desk.python(f"pyautogui.scroll(-3, {x}, {y})", "wheel")
        until(lambda: board.posts, "scroll-missed")
        row["scroll_ms"] = milliseconds(start)
        require(board.posts == [["shown", True]], "untrusted-scroll")
        x, y = until(lambda: locate(desk, (51, 181, 121)), "missing-card")
        tx, ty = until(lambda: locate(desk, (98, 61, 172)), "missing-slot")
        start = now()
        if desk.t3:
            desk.text("drag", "drag", x1=x, y1=y, x2=tx, y2=ty)
        else:
            desk.python(f"drag({x}, {y}, {tx}, {ty})", "drag")
        until(lambda: len(board.posts) > 1, "drag-missed")
        row["drop_ms"] = milliseconds(start)
        require(board.posts[1:] == [["end", True, [[board.item, True, True, True]]]], "wrong-drop")
    finally:
        row["hits"], row["posts"] = board.hits, board.posts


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
            tasks = [orders, drag, clicks] if PLAN.get("gestures") else [orders, clicks]
            if PLAN.get("edits"):
                tasks.insert(1, edits)
            passed = [exercise(arm, int(seed), task, site) for task in tasks]
        finally:
            site.shutdown()
    sys.exit(0 if all(passed) else 1)

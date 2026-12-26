"""Screen-guided warm sessions using the products' real PNG and mouse tools."""
import base64
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import time

from client import Desktop, until
from metrics import Failure, counters, milliseconds, now, require, snapshot, spent
from review_site import Board, COUNT, ROUTES, BADGES, BUTTONS, accent
from schedule import cells
from site_fixture import digest


def locate(image, index):
    """Read badge and both buttons solely from this full-screen image.

    Look for solid horizontal runs in the padding above labels. Require the
    current step's accent to reject a stale frame during a page transition.
    Return None for a missing or ambiguous visual target. Never guess a click.
    """
    data = image.convert("RGB").tobytes()

    def find(color, width):
        offset = data.find(bytes.fromhex(color) * width)
        if offset < 0 or offset % 3:
            return None
        y, x = divmod(offset // 3, image.width)
        return x, y

    marker = find(accent(index), 48)
    visible = [route for route in ROUTES if find(BADGES[route], 50)]
    buttons = {route: find(BUTTONS[route], 180) for route in ROUTES}
    if not marker or len(visible) != 1 or not all(buttons.values()):
        return None
    left, right = sorted(buttons.values())
    if left[1] != right[1] or right[0] - left[0] != 214 or left[0] != marker[0] or left[1] <= marker[1]:
        return None
    route, = visible
    x, y = buttons[route]
    return dict(route=route, x=x+100, y=y+31, marker=marker, buttons=buttons)


def capture(desk, index, record, example):
    from PIL import Image
    start = now()
    record["frames"] = 0
    while True:
        parts = (desk.tool("screenshot", "review") if desk.t3 else
                 desk.tool("python", "review", code="view(0)"))
        images = [b for b in parts if b["type"] == "image"]
        require(len(images) == 1, "image-count")
        png = base64.b64decode(images[0]["data"], validate=True)
        record["frames"] += 1
        with Image.open(BytesIO(png)) as image:
            require(image.format == "PNG" and image.size == ((1440, 900) if desk.t3 else (1280, 800)),
                    "image-size")
            hit = locate(image, index)
            if hit:
                record.update(hit, image_bytes=len(png), image_sha256=digest(png),
                              size=image.size, see_ms=milliseconds(start))
                # One tight crop per arm and VM of only the synthetic stock widget.
                if example:
                    x, y = hit["marker"]
                    crop = image.crop((x, y, x + 510, hit["y"] + 31)).convert("RGB")
                    buf = BytesIO()
                    crop.save(buf, "PNG")
                    record["widget_png"] = base64.b64encode(buf.getvalue()).decode("ascii")
                return hit
        require(milliseconds(start) < 4000, "visual-target")
        time.sleep(.04)


def review(desk, site, ticket, row, begin):
    desk.start()
    desk.screen()
    row.update(screen_ms=milliseconds(begin), display=desk.display)
    desk.open_url(site.url(ticket, "review"))
    until(lambda: 0 in ticket.ready, "first-page", 15)
    for index, item in enumerate(ticket.skus):
        step = dict(index=index, ok=False)
        row["steps"].append(step)
        started = now()
        desk.focus(f"Review {index} {ticket.tag}", 3)
        hit = capture(desk, index, step, index == 0 and row["n"] == 1)
        desk.focus(f"Review {index} {ticket.tag}", 3)
        desk.keys((item,), stage="code")
        until(lambda: index in ticket.first, "trusted-code")
        if index == 0:
            row["input_ms"] = milliseconds(begin)
        step["input_ms"] = milliseconds(started)
        if desk.t3:
            desk.text("click", "route", x=hit["x"], y=hit["y"])
        else:
            desk.python(f'pyautogui.click({hit["x"]}, {hit["y"]})', "route")
        until(lambda: ticket.matches(index), "order-outcome")
        desk.focus(f"Review {index + 1} {ticket.tag}", 3)
        require(now() <= desk.deadline, "budget")
        step.update(ok=True, ms=milliseconds(started), finished_ms=milliseconds(begin))


def exercise(lab):
    for _, n in cells(lab.seed, ("review",)):
        tickets = [Board(lab.seed, n, i) for i in range(n)]
        rows = [dict(n=n, task="review", i=i, tag=t.tag, calls=[], steps=[], ok=False)
                for i, t in enumerate(tickets)]
        desks = [Desktop(lab.arm, "review-" + t.tag, n, rows[i]["calls"]) for i, t in enumerate(tickets)]

        def attempt(i):
            row = rows[i]
            try:
                desks[i].deadline = begin + 90
                review(desks[i], lab.site, tickets[i], row, begin)
                require(len(row["steps"]) == COUNT and tickets[i].matches(COUNT - 1), "unfinished")
                row["ok"] = True
            except Exception as exc:
                row["error"] = str(exc) if isinstance(exc, Failure) else type(exc).__name__
            row.update(finish_ms=milliseconds(begin), site=tickets[i].evidence())
            lab.emit("episode", **row)

        with ThreadPoolExecutor(max_workers=n) as pool:
            before = counters()
            begin = now()
            list(pool.map(attempt, range(n)))
            end = milliseconds(begin)
            usage = spent(before)
            snap = snapshot()
            retiring = now()
            list(pool.map(lambda i: lab.stop(desks[i], "review", n, i), range(n)))
            lab.emit("batch", task="review", n=n, total=n, passed=sum(r["ok"] for r in rows),
                     orders=sum(s["ok"] for r in rows for s in r["steps"]),
                     wall_ms=end, stop_ms=milliseconds(retiring), snapshot=snap, cpu=usage)

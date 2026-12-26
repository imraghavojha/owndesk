"""Revisit the four-second screen failure in run 49068909162.

Preserve the serial four-desktop start, odd paste, idle wait, per-key barrier,
pixel, four-second bound and stop profiles from tests/verify/bench.py. Never
send a second input after a miss. The first cohort uses the original HTML.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import time
from urllib.parse import quote

from client import Desktop, token
from metrics import Failure, counters, milliseconds, now, require, snapshot, spent
from schedule import PLAN

COLORS = ("2056ad", "8e2468", "53a82c", "cc7629")
TRACE = "bcdefg"
EVENTS = """<script>
window.observed={};
for (const name of ['keydown','keyup','paste','beforeinput','input','blur','focus'])
  addEventListener(name,e=>{if(e.isTrusted) observed[name]=(observed[name]||0)+1},true)
</script>"""


def rgb(color, odd):
    return tuple(c ^ (255 if odd else 0) for c in bytes.fromhex(color))


def ack_code(color, odd):
    return f"""
limit = time.monotonic() + 4
while pyautogui.pixel(640, 450) != {rgb(color, odd)!r}:
    if time.monotonic() >= limit:
        raise TimeoutError('no acknowledged input')
    time.sleep(.01)
log("ack")"""


def start_code(color, events):
    alternate = bytes(rgb(color, True)).hex()
    html = f"""<!doctype html><title>Bench</title><body style="background:#{color}">
<input autofocus oninput="document.body.style.background=this.value.length%2?'#{alternate}':'#{color}'">"""
    url = "data:text/html," + quote(html + (EVENTS if events else ""))
    return "\n".join(["p = browser()", f"p.goto({url!r})", "p.bring_to_front()\np.locator('input').focus()",
                      f"paste_text('é{color}')", ack_code(color, True)])


def assess(desk, color, step):
    """Read the affected field without refocusing it or waiting for another key."""
    expected = "é" + color + TRACE[:step]
    code = f'''import json
info = {{}}
try:
    front = windows().splitlines()[0].lower()
    info.update(window="chrome" in front and "[focused]" in front,
                pixel=pyautogui.pixel(640,450) == {rgb(color, len(expected) % 2)!r})
except Exception:
    info["screen_error"] = True
try:
    info["closed"] = p.is_closed()
    info.update(p.locator("input").evaluate("""(el,expected) => ({{
        page: document.hasFocus(), visible: !document.hidden,
        field: document.activeElement === el, exact: el.value === expected,
        length: el.value.length, events: window.observed || null,
        paint: getComputedStyle(document.body).backgroundColor ===
            'rgb{rgb(color, len(expected) % 2)}'
    }})""", {expected!r}, timeout=1800))
except Exception:
    info["page_error"] = True
log("CHECK",json.dumps(info))'''
    try:
        line = desk.python(code, "check")
        return json.loads(next(s[6:] for s in line.splitlines() if s.startswith("CHECK ")))
    except Exception as exc:
        return {"probe_error": type(exc).__name__}


def verified_image(desk, color):
    from PIL import Image
    parts = desk.tool("python", "final-view", code="view(0)")
    images = [part for part in parts if part["type"] == "image"]
    require(len(images) == 1, "screenshot-count")
    with Image.open(BytesIO(base64.b64decode(images[0]["data"]))) as screen:
        require(screen.size == (1280, 800) and screen.convert("RGB").getpixel((640, 450)) == rgb(color, True),
                "screenshot-pixel")


def foreground(desk):
    """One post-idle read in the instrumented cohort. No focus or input requests."""
    try:
        # The historical first call is the entire paste, bypassing screen().
        if not desk.display:
            desk.bind_own_display()
        title = desk.read("xdotool", "getactivewindow", "getwindowname").lower()
        return dict(window=bool(title.strip()), chrome="chrome" in title, bench="bench" in title)
    except Exception as exc:
        return dict(error=type(exc).__name__)


def trace(lab, cohort, restart, threads):
    start = now()
    scenario = PLAN["suite"] == "forensics"
    fault = (None, "occlude", "address", "close")[restart] if scenario else None
    row = dict(cohort=cohort, restart=restart, events=scenario or bool(cohort % 2),
               fault=fault, ok=False, steps=[])
    desks = [Desktop(lab.arm, name, 4, []) for name in threads]
    row["tokens"] = [token(t) for t in threads]
    row["calls"] = [d.calls for d in desks]
    step = 0

    def marks(index):
        try:
            desk = desks[index]
            desk.deadline = now() + 90
            if step == 0:
                desk.start()
                code = start_code(COLORS[index], row["events"])
            else:
                code = f"pyautogui.press({TRACE[step-1]!r})" + ack_code(COLORS[index], step % 2 == 0)
            reply = desk.python(code, f"input{step}")
            require("ack" in reply.splitlines(), "missing-ack")
            return True
        except Exception as exc:
            return str(exc) if isinstance(exc, Failure) else type(exc).__name__

    try:
        with ThreadPoolExecutor(4) as pool:
            for step in range(7):
                result = list(map(marks, range(4))) if step == 0 else list(pool.map(marks, range(4)))
                row["steps"].append(result)
                if result != [True] * 4:
                    # No replay, no focus change. Grade every screen immediately.
                    row["failed_step"] = step
                    row["checks"] = list(pool.map(lambda i: assess(desks[i], COLORS[i], step), range(4)))
                    row["at_error"] = snapshot()
                    if fault and step == 1 and "acknowledged input" in str(result[0]) and result[1:] == [True] * 3:
                        row["expected_miss"] = True
                        return
                    raise Failure("acknowledgment")
                if step == 0:
                    if fault:
                        perturb(desks[0], fault)
                    time.sleep(6)
                    row["before"] = snapshot()
                    base = counters()
                    t = now()
                    time.sleep(8)
                    row["idle"] = dict(ms=milliseconds(t), cpu=spent(base))
                    row["settled"] = snapshot()
                    if row["events"]:
                        row["pre_key"] = list(pool.map(foreground, desks))
        row["checks"] = [assess(d, c, step) for d, c in zip(desks, COLORS)]
        require(all(check.get("exact") for check in row["checks"]), "wrong-field")
        for d, color in zip(desks, COLORS):
            for name in ("windows", "ui"):
                out = d.python(f"log({name}())", name)
                require(out and "unavailable" not in out and "timed out" not in out, "text-read")
            verified_image(d, color)
        require(not fault, "miss-not-detected")
        row["ok"] = True
    except Exception as exc:
        row["error"] = str(exc) if isinstance(exc, Failure) else type(exc).__name__
    finally:
        row["ms"] = milliseconds(start)
        lab.emit("trace", **row)
        for i, desk in enumerate(desks):
            lab.stop(desk, "trace", 4, i)


def exercise(lab):
    for cohort in range(PLAN["cohorts"]):
        threads = [f"diag-{lab.seed}-{cohort}-{i}" for i in range(4)]
        for restart in range(4):
            print("TRACE", lab.arm, cohort, restart)
            trace(lab, cohort, restart, threads)


def perturb(desk, fault):
    """One intentional intervention on display zero before the 6+8 second quiet period."""
    if fault == "occlude":
        # Override-redirect prevents a focus transfer. The underlying Chrome field still receives keys.
        code = """from Xlib import X, display as xd
blocker = xd.Display()
overlay = blocker.screen().root.create_window(620,430,40,40,0,X.CopyFromParent,
          background_pixel=0x101010,override_redirect=True)
overlay.map()
blocker.sync()
assert pyautogui.pixel(640,450) == (16,16,16)"""
    elif fault == "address":
        code = "pyautogui.hotkey('ctrl','l')"
    elif fault == "close":
        code = "pyautogui.hotkey('alt','f4')"
    else:
        raise ValueError(fault)
    desk.python(code, "controlled-" + fault)

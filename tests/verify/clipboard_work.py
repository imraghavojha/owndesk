"""Measure the clipboard owner after a real Chrome rich copy and repeated Unicode pastes."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
import subprocess
import sys
import time

from bench import environment, idle
from lab import RESULTS, elapsed, leaves, no_locks, require, run_lab, runtime
import meter
from runtime import verify_desktop


def read(display, thread):
    env = dict(os.environ, DISPLAY=display, XAUTHORITY=str(runtime(thread) / "Xauthority"))

    def get(name):
        return subprocess.check_output(["xclip", "-o", "-selection", "clipboard", "-target", name],
                                       stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=5)
    keys = set(get("TARGETS").decode().splitlines())
    skip = {"TIMESTAMP", "TARGETS", "MULTIPLE", "SAVE_TARGETS", "INCR",
            "DELETE", "INSERT_SELECTION", "INSERT_PROPERTY"}
    return {name: get(name) for name in sorted(keys - skip)}


async def exercise(lab, row):
    n = row["count"]
    threads = [lab.new("clip") for _ in range(n)]
    desktop = []
    sessions = []
    before = []
    groups = []

    def grade():
        for t, display, snapshot in zip(threads, desktop, before):
            current = read(display, t)
            # GTK can also advertise additional text conversions.
            require(all(current.get(k) == v for k, v in snapshot.items()), "wrong clipboard")

    async def sample(phase, connected):
        row["phase"] = phase
        snap, usage = await idle(lab, threads, groups)
        row[phase] = dict(snapshot=snap, idle=usage)
        counts = snap["processes"]
        lab.event(phase, pss=sum(snap["pss_kib"].values()), held=snap["pss_kib"].get("clipboard", 0),
                  owners=counts.get("clipboard", 0))
        require(counts["Xtigervnc"] == n == snap["breakdown"]["chrome.browser"]["count"], "wrong browser count")
        require(counts.get("clipboard", 0) == (0 if phase=="copied" else n), "missing or leaked clipboard")
        for k in ["front", "worker", "playwright"]:
            require(counts.get(k, 0) == (n if connected else 0), "unexpected agent")
        grade()

    row["phase"] = "start"
    async with AsyncExitStack() as stack:
        for i, t in enumerate(threads):
            session = await stack.enter_async_context(lab.connect(t, AGENT_DESKTOP_MAX=str(n)))
            sessions.append(session)
            text = f"Shipment · 東京 {i}"
            await lab.ask(session, f"""
p = browser()
p.set_content('<div contenteditable="true"><strong>{text}</strong></div><textarea></textarea>')
p.bring_to_front()
origin = p.locator('div')
origin.focus()
origin.press('Control+a')
origin.press('Control+c')
target = p.locator('textarea')
target.focus()
import json
p.evaluate('''() => {{
  window.seen = {{}}
  for (const k of ['keydown','paste','beforeinput','input','blur']) addEventListener(k, e=>{{
    if(!e.isTrusted || (k=='keydown' && e.key!='v')) return
    seen[k]++
    if(k=='keydown') seen.time=performance.now()
    if(k=='paste') {{
      seen.types=e.clipboardData.types.includes('text/plain')
      seen.lag=Math.round(performance.now()-seen.time)
      if(window.read) seen.loaded=e.clipboardData.getData('text/plain')==window.expected
    }}
    if(k=='beforeinput') {{
      seen.ready=Math.round(performance.now()-seen.time)
      seen.match=e.data==window.expected
      seen.empty=e.data==null || e.data==''
    }}
  }},true)
}}''')
""")
            display, _ = verify_desktop(lab.release, t, chrome=True)
            groups.append(lab.observe(t))
            desktop.append(display)
            snapshot = read(display, t)
            lab.event("formats", n=len(snapshot), plain=int(snapshot.get("UTF8_STRING")==text.encode()),
                      html=int(b"<strong" in snapshot.get("text/html", b"")))
            require(snapshot.get("UTF8_STRING")==text.encode() and b"<strong" in snapshot.get("text/html", b""),
                    "missing rich clipboard")
            before.append(snapshot)
        await sample("copied", True)
        row["phase"] = "paste"
        row["times"] = []
        cpu = meter.cpu()
        row["miss"] = []
        for step in range(100):
            async def paste(s, i):
                expected = f"Édition {i} 行 {step}"
                start = time.monotonic()
                result = await lab.ask(s, f"""
target.fill('')
target.focus()
p.evaluate('''([text,read])=>{{
  window.read=read
  window.expected=text
  window.seen={{keydown:0,paste:0,beforeinput:0,input:0,blur:0,
               time:-1,types:0,lag:-1,loaded:-1,ready:-1,match:0,empty:0}}
}}''', [{expected!r}, {step}%2])
probe=paste_text({expected!r})
actual = target.input_value()
log(json.dumps([actual == {expected!r}, not actual, actual.startswith("Shipment"), actual.startswith("Édition"),
    p.evaluate('document.hasFocus() && document.activeElement.tagName=="TEXTAREA"'),
    *p.evaluate('Object.values(seen)'),probe]))
""")
                (exact, blank, original, steptext, focused, down, paste, beforeinput, entered, blur,
                 _, plain, lag, loaded, ready, match, empty, probe) = json.loads(result)
                if probe:
                    row.setdefault("probe", []).append(dict(n=i,step=step,ms=elapsed(start),ready=ready,loaded=int(loaded),
                                                   match=int(match),entered=entered,**probe))
                row.setdefault("details", []).append([int(plain), lag, int(loaded), ready, int(match), int(empty)])
                if not exact or [down, paste, beforeinput, entered]!=[1,1,1,1]:
                    miss = dict(n=i, step=step, exact=int(exact), blank=int(blank), source=int(original),
                                marker=int(steptext), focused=int(focused), down=down, paste=paste,
                                before=beforeinput, entered=entered, blur=blur, ms_wait=elapsed(start),
                                plain=int(plain), lag=lag, loaded=int(loaded), ready=ready,
                                match=int(match), empty=int(empty))
                    row["miss"].append(miss)
                    lab.event("miss", **miss)
                return elapsed(start)
            row["times"].extend(await asyncio.gather(*(paste(s, i) for i,s in enumerate(sessions))))
            grade()
        row["trace_cpu_s"] = meter.cpu() - cpu
        await sample("pasted", True)
        row["phase"] = "disconnect"
    await sample("detached", False)
    for t, display in zip(threads, desktop):
        require(verify_desktop(lab.release, t, chrome=True, worker=False)[0] == display, "new display")
        no_locks(t)
    row["phase"] = "stop"
    for t in threads:
        lab.stop(t)


async def test(lab):
    rev, arm, repeat, _ = sys.argv[2:6]
    runner = environment()
    for count in (4,):
        row = dict(revision=rev, arm=arm, repeat=int(repeat), count=count,
                   runner=runner, success=False)
        try:
            await exercise(lab, row)
            row.update(success=not row["miss"], phase="miss" if row["miss"] else "done")
        except BaseException as exc:
            row.update(errors=[type(e).__name__ for e in leaves(exc)])
            raise
        finally:
            with (RESULTS/"metrics.jsonl").open("a") as out:
                print(json.dumps(row, separators=(",", ":")), file=out)


    require(int(repeat) < 3 or all(json.loads(x)["success"] for x in (RESULTS/"metrics.jsonl").read_text().splitlines()),
            "observed input misses")

if __name__ == "__main__":
    run_lab(test, "bench")

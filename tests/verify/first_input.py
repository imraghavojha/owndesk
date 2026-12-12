"""Race first Chrome keyboard input on a new display. Never repeat a failed paste."""
import asyncio
import json
import sys
import time
from contextlib import AsyncExitStack
from urllib.parse import quote

from bench import first_code, web
from isolation import COLORS, open_probe
from lab import HOME, RESULTS, elapsed, require, run_lab
from runtime import cgroup, ctl, properties, verify_desktop
from browser import counters


# Count actual trusted events. Don't poll for readiness or attach more clients
# until after the exact first-action path used by the performance harness.
EVENTS = quote("""<script>
window.observed = [0,0,0,0,0,0,0];
['keydown','keyup','paste','beforeinput','input','blur','focus'].forEach(
  (name, index) => addEventListener(name, event => {
    if (event.isTrusted) observed[index]++
  }, true))
</script>""")


async def trial(lab, session, color, output, competing, row):
    start = time.monotonic()
    if competing:
        await open_probe(lab, session, output, color)
    code = first_code("chrome", color, output).replace(web(color), web(color) + EVENTS)
    marker = "é" + color
    code = code.replace("paste_text('é')", f"paste_text({marker!r})")
    if competing:
        code = code.replace("p.bring_to_front()\n", "")
    row["launch_ms"] = elapsed(start)
    success = False
    try:
        success = await lab.ask(session, code) == "ack"
    except AssertionError:
        pass
    row.update(cold_ms=elapsed(start), acknowledged=success)
    # A second call observes, without repeating anything. Never send page
    # contents, clipboard data or titles to the observer.
    reply = await lab.ask(session, """
import json
active = windows().splitlines()[0].lower()
flags = p.evaluate('''() => {
  const e = document.querySelector("input")
  return [document.hasFocus(), document.activeElement === e, e?.value === "é",
          e?.value.length > 0, document.visibilityState === "visible", ...window.observed]
}''')
log(json.dumps([("chrome" in active and "[focused]" in active), *flags]))
""".replace("é", marker))
    flags = json.loads(reply)
    require(len(flags) == 13 and all(type(x) in (bool, int) for x in flags), "invalid observation")
    row.update(zip("window page field exact entered visible down up paste beforeinput input blur focus".split(), flags))
    row["untouched"] = not competing or output.read_bytes() == b""
    row["ok"] = all(row[k] for k in ("untouched", "window", "page", "field", "exact", "visible",
                                     "acknowledged")) and row["paste"] == row["input"] == 1
    if not row["ok"]:
        lab.event("first-input-error", **{k: int(v) for k, v in row.items() if type(v) in (int, bool)})


async def test(lab):
    rev, arm, repeat = sys.argv[2:5]
    failures = 0
    name = "agent-desktops.slice"
    ctl("start",name)
    pool = cgroup(properties(name,"ControlGroup")["ControlGroup"])
    require(pool.name==name and (pool / "memory.high").read_text().strip()=="max","pressure state")
    load = {(1,False):440, (1,True):460, (2,False):740, (2,True):790, (4,False):1330, (4,True):1450}
    for competing in (False, True):
        for count in (1, 2, 4):
            threads = [lab.new("keypress") for _ in range(count)]
            for returning in (False, True):
                before=counters(pool)
                high=load[count,competing]<<20
                ctl("set-property","--runtime",name,f"MemoryHigh={high}")
                try:
                    require(int((pool / "memory.high").read_text())==high,"threshold")
                    rows = [dict(revision=rev, arm=arm, repeat=int(repeat), count=count, index=i,
                                 competing=competing, returning=returning, ok=False) for i in range(count)]
                    async with AsyncExitStack() as stack:
                        sessions = [await stack.enter_async_context(lab.connect(t, AGENT_DESKTOP_MAX=str(count)))
                                    for t in threads]
                        answers = await asyncio.gather(*(trial(lab, s, color, HOME / (t + ".txt"), competing, row)
                            for t, color, s, row in zip(threads, COLORS, sessions, rows)), return_exceptions=True)
                        with (RESULTS / "first.jsonl").open("a") as f:
                            for row, error in zip(rows, answers):
                                if error is not None:
                                    row.update(ok=False, failed=type(error).__name__)
                                print(json.dumps(row), file=f)
                                failures += int(not row["ok"])
                        for thread in threads:
                            verify_desktop(lab.release, thread, chrome=True)
                            lab.observe(thread)
                    delta = counters(pool)
                    for k in ("high","some_us","oom","oom_kill"):
                        delta[k]-=before[k]
                    lab.event("reclaim", high=delta["high"], us=delta["some_us"], killed=delta["oom_kill"])
                    require(not delta["oom"] and not delta["oom_kill"],"OOM")
                    require(delta["high"] and delta["some_us"],"insufficient pressure")
                    for t in threads:
                        lab.stop(t)
                    lab.event("first-input", count=count, competing=int(competing), returning=int(returning),
                              failures=failures)
                finally:
                    ctl("set-property","--runtime",name,"MemoryHigh=infinity")
    require(not failures, "missed or duplicated first Chrome input")


if __name__ == "__main__":
    run_lab(test, "first")

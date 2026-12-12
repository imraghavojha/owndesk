"""Race first Chrome keyboard input on a new display. Never repeat a failed paste."""
import asyncio
import json
import sys
import time
from contextlib import AsyncExitStack
from urllib.parse import quote

from bench import environment, first_code, marker
from browser import counters, pressure
from isolation import COLORS, open_probe
from lab import HOME, RESULTS, elapsed, require, run_lab
import meter
from runtime import cgroup, ctl, properties, verify_desktop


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
    code = first_code("chrome", color, output, events=EVENTS, competing=competing)
    batch = time.monotonic()
    row["probe_ms"] = elapsed(start)
    success = False
    try:
        success = await lab.ask(session, code) == "ack"
    except AssertionError:
        pass
    row.update(cold_ms=elapsed(start), acknowledged=success)
    # A second call observes, without repeating anything. Never send page
    # contents, clipboard data or titles to the observer.
    reply = await lab.ask(session, f"expected = {marker(color)!r}\n" + """
import json
active = windows().splitlines()[0].lower()
flags = p.evaluate('''expected => {
  const e = document.querySelector("input")
  return [document.hasFocus(), document.activeElement === e, e?.value === expected,
          e?.value.length > 0, document.visibilityState === "visible", ...window.observed]
}''', expected)
log(json.dumps([[("chrome" in active and "[focused]" in active), *flags], stamps]))
""")
    flags, stamps = json.loads(reply)
    require(len(stamps) == 5 and batch <= stamps[0] and stamps == sorted(stamps), "incomplete timings")
    stages = ("attach_ms", "browser_ms", "navigation_ms", "focus_ms", "paste_ms")
    for key, a, b in zip(stages, [batch, *stamps], stamps):
        row[key] = round((b - a)*1000, 3)
    row["visible_ms"] = round(row["cold_ms"] - (stamps[-1] - start)*1000, 3)
    require(len(flags) == 13 and all(type(x) in (bool, int) for x in flags), "invalid observation")
    row.update(zip("window page field exact entered visible down up paste beforeinput input blur focus".split(), flags))
    row["untouched"] = not competing or output.read_bytes() == b""
    row["ok"] = all(row[k] for k in ("untouched", "window", "page", "field", "exact", "visible",
                                     "acknowledged")) and row["paste"] == row["input"] == 1
    if not row["ok"]:
        lab.event("first-input-error", **{k: int(v) for k, v in row.items() if type(v) in (int, bool)})


# Tight enough to exercise reclaim at cold start. Equally applied to A
# and B. Each second number includes the competing GTK windows.
LIMIT_MIB = {1: (440, 460), 2: (740, 790), 4: (1330, 1450)}


async def series(lab, pool, threads, base):
    n, competing, high = len(threads), base["competing"], base["limit_bytes"]
    rows = [dict(base, index=i, ok=False) for i in range(n)]
    before = counters(pool)
    failures = 0
    with pressure(pool, high), (RESULTS / "first.jsonl").open("a") as log:
        async with AsyncExitStack() as stack:
            sessions = [await stack.enter_async_context(lab.connect(t, AGENT_DESKTOP_MAX=str(n))) for t in threads]
            start = meter.cpu()
            answers = await asyncio.gather(*(
                trial(lab, s, color, HOME / (t + ".txt"), competing, row)
                for t, color, s, row in zip(threads, COLORS, sessions, rows)), return_exceptions=True)
            series_cpu = meter.cpu() - start
            after = counters(pool)
            delta = {k: after[k] - before[k] for k in ("high", "some_us", "oom", "oom_kill")}
            for row, error in zip(rows, answers):
                if error is not None:
                    row.update(ok=False, failed=type(error).__name__)
                print(json.dumps(dict(row, pressure=delta, series_cpu_s=series_cpu)), file=log, flush=True)
                failures += int(not row["ok"])
            require(not delta["oom"] and not delta["oom_kill"], "OOM")
            if high is not None:
                require(delta["high"] > 0 and delta["some_us"] > 0, "insufficient pressure")
            for thread in threads:
                verify_desktop(lab.release, thread, chrome=True)
                lab.observe(thread)
        for t in threads:
            lab.stop(t)
    return failures


async def test(lab):
    rev, arm, repeat, plan = sys.argv[2:6]
    require(plan in ("first", "first-pressure"), "wrong startup plan")
    runner = environment()
    failures = 0
    name = "agent-desktops.slice"
    ctl("start", name)
    pool = cgroup(properties(name, "ControlGroup")["ControlGroup"])
    for competing in (False, True):
        for count in (1, 2, 4):
            threads = [lab.new("keypress") for _ in range(count)]
            high = LIMIT_MIB[count][competing] << 20 if plan == "first-pressure" else None
            for returning in (False, True):
                base = dict(revision=rev, arm=arm, repeat=int(repeat), count=count, competing=competing,
                            returning=returning, limit_bytes=high, runner=runner, plan=plan)
                failures += await series(lab, pool, threads, base)
                lab.event("first-input", count=count, competing=int(competing), returning=int(returning),
                          failures=failures)
    require(not failures, "missed or duplicated first Chrome input")


if __name__ == "__main__":
    run_lab(test, "first")

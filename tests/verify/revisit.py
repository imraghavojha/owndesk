"""Measure an attached desktop after applications exit. Keep the Python namespace intact."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
import sys
import time

from bench import environment, idle
from browser import open_tabs, transact, rendered
from lab import HOME, RESULTS, elapsed, leaves, require, run_lab, until
import meter
from runtime import DATA, token, verify_desktop, worker_pid
from tasks import catalog


async def exercise(lab, row):
    count = row["count"]
    threads = [lab.new("web") for _ in range(count)]
    async with AsyncExitStack() as stack:
        row["phase"] = "attach"
        sessions = [await stack.enter_async_context(lab.connect(t, AGENT_DESKTOP_MAX=str(count))) for t in threads]
        for i, s in enumerate(sessions):
            require(await lab.ask(s, f"marker = [{i}]\nlog(windows())") == "No app windows.", "not empty")
        groups = [lab.observe(t) for t in threads]
        workers = [worker_pid(g, lab.release) for g in groups]
        addresses = [verify_desktop(lab.release, t) for t in threads]

        async def sample(name, *, opened=False):
            row["phase"] = name
            snap, usage = await idle(lab, threads, groups)
            row[name] = dict(snapshot=snap, idle=usage)
            p = snap["processes"]
            lab.event(name, pss_kib=sum(snap["pss_kib"].values()), driver=snap["pss_kib"].get("playwright", 0),
                      browser=p.get("chrome", 0), worker=snap["pss_kib"]["worker"])
            require(p.get("worker") == p.get("front") == p.get("Xtigervnc") == count and not p.get("native"),
                    "wrong desktop processes")
            require((p.get("chrome", 0) > 0) == opened, "browser state")
            require([worker_pid(g, lab.release) for g in groups] == workers, "worker reset")
            require([verify_desktop(lab.release, t, chrome=opened) for t in threads] == addresses, "replaced desktop")

        await sample("empty")
        row["phase"] = "native"
        for s in sessions:
            require("galculator" in (await lab.ask(s, "log(launch('galculator'))")).lower(), "no calculator")
            await lab.ask(s, """assert 'galculator' in windows().splitlines()[0].lower()
pyautogui.write("34", interval=.15)
pyautogui.press("*")
pyautogui.write("14", interval=.15)
pyautogui.press("enter")""")
            require("476" in await lab.ask(s, "log(ui())"), "calculation")
            await lab.ask(s, "pyautogui.hotkey('alt', 'f4')")
        await sample("after_native")
        with catalog.shop() as (url, records):
            for turn in range(1):
                row["phase"] = "open"
                start = time.monotonic()
                cpu = meter.cpu()
                starts = await asyncio.gather(*(open_tabs(lab, s, url, i,
                    HOME / "Downloads" / f"{t}-{4*turn}.csv", 4*turn)
                    for i, (s, t) in enumerate(zip(sessions, threads))))
                row[f"launch{turn}"] = dict(ms=starts, wall_ms=elapsed(start), cpu_s=meter.cpu()-cpu)
                row["phase"] = "orders"
                for step in range(4):
                    await asyncio.gather(*(transact(lab, s, i, step+4*turn) for i, s in enumerate(sessions)))
                    catalog.verify(records, count, step+4*turn+1)
                for s in sessions:
                    await rendered(lab, s)
                await sample(f"open{turn}", opened=True)
                row["phase"] = "close"
                start = time.monotonic()
                cpu = meter.cpu()
                for s in sessions:
                    await lab.ask(s, """assert len(ctx.pages)==3
assert 'chrome' in windows().splitlines()[0].lower()
previous = [p,sales,notes]
closed = []
for tab in previous:
    tab.on("close", lambda tab: closed.append(tab))
pyautogui.hotkey('alt', 'f4')""")
                await until(lambda: not any(os.path.lexists(DATA / token(t) / "chrome/SingletonLock")
                                            for t in threads), timeout=15)
                row[f"close{turn}"] = dict(ms=elapsed(start), cpu_s=meter.cpu()-cpu)
                # First take a reading without another batch after Quit.
                await sample(f"quiet{turn}")
                start = time.monotonic()
                cpu = meter.cpu()
                for i, s in enumerate(sessions):
                    require(await lab.ask(s, f"assert marker == [{i}]\nlog(windows())") == "No app windows.",
                            "lost work or remaining app")
                row[f"post{turn}"] = dict(ms=elapsed(start), cpu_s=meter.cpu()-cpu)
                await sample(f"after{turn}")
                if row["arm"] == "B":
                    require(not row[f"after{turn}"]["snapshot"]["processes"].get("playwright"), "driver left")
                for s in sessions:
                    state = await lab.ask(s, "log([len(closed), sum(t.is_closed() for t in previous)])")
                    events, pages = json.loads(state)
                    row.setdefault(f"callbacks{turn}", []).append([events, pages])
                    lab.event("callbacks", observed=events, closed=pages)
                    row["phase"] = "finally"
                    # A common Playwright cleanup. A human can close a window
                    # while a script holds a Page until its next guarded call.
                    outcome = await lab.ask(s, """
from playwright.sync_api import Error
try:
    p.close()
except Error as exc:
    if "Event loop is closed" in str(exc):
        log("stopped")
    else:
        log("error")
else:
    log([len(closed),sum(t.is_closed() for t in previous)])
""")
                    row["finally_ok"] = outcome == "[3, 3]"
                    lab.event("finally", idempotent=int(row["finally_ok"]), stopped=int(outcome == "stopped"))
                    require(row["finally_ok"], "cleanup of previously closed page")
        row["phase"] = "disconnect"
    for thread in threads:
        lab.stop(thread)
    row.update(success=True, phase="done")


async def test(lab):
    sha, arm, repeat, _ = sys.argv[2:]
    for n in (1,):
        row = dict(revision=sha, arm=arm, repeat=int(repeat), count=n, success=False, runner=environment())
        try:
            await exercise(lab, row)
        except BaseException as exc:
            row["failures"] = [type(e).__name__ for e in leaves(exc)]
            raise
        finally:
            with (RESULTS / "revisit.jsonl").open("a") as out:
                print(json.dumps(row, separators=(",", ":")), file=out)


if __name__ == "__main__":
    run_lab(test, "revisit")

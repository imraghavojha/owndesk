"""Locate idle CPU and dispatches in a live browser with and without focus."""
import asyncio
from collections import Counter
from contextlib import AsyncExitStack
import json
import sys
import time

from bench import environment
from browser import open_tabs, rendered, transact
from lab import HOME, RESULTS, elapsed, leaves, require, run_lab
import meter
from runtime import properties, verify_desktop
from tasks import catalog


async def observe(lab, threads, groups, row, kind):
    def reaper():
        name = "LastTriggerUSecMonotonic"
        return properties("agent-desktop-reaper.timer", name)[name]

    await asyncio.sleep(6)
    for period in range(2):
        trigger = reaper()
        before = meter.snapshot(threads, groups)
        start = time.monotonic()
        initial = meter.cpu()
        await asyncio.sleep(60)
        spent = meter.cpu() - initial
        duration = time.monotonic() - start
        after = meter.snapshot(threads, groups)
        fired = trigger != reaper()
        require(duration >= 60 and spent >= 0, "too short")
        usage = meter.interval(before, after, spent, duration)
        cost, schedules = Counter(), Counter()
        for key, (ns, events) in after.tasks.items():
            a, b = before.tasks.get(key, (0,0))
            label = after.types[key[:2]]
            cost[label] += (ns-a)/1e9
            schedules[label] += events-b
        require(abs(sum(cost.values()) - sum(usage["live_cpu_s"].values())) < 1e-6, "CPU accounting")
        require(sum(schedules.values()) == sum(usage["schedules"].values()), "wakeups")
        p = after["processes"]
        require(p["front"] == p["worker"] == p["playwright"] == p["Xtigervnc"] ==
                after["breakdown"]["chrome.browser"]["count"] == len(threads), "lost session")
        require(p.get("native",0) == (len(threads) if kind == "background" else 0), "foreground")
        row.setdefault(kind, []).append(dict(period=period, usage=usage, cost=cost, schedules=schedules,
                                             breakdown=after["breakdown"], fired=fired))
        lab.event(kind, minute=period+1, cpu=round(spent,4), reaper=int(fired), events=sum(schedules.values()))


async def exercise(lab, row):
    threads = [lab.new("web") for _ in range(4)]
    with catalog.shop() as (url, records):
        async with AsyncExitStack() as stack:
            sessions = []
            for i,t in enumerate(threads):
                s = await stack.enter_async_context(lab.connect(t, AGENT_DESKTOP_MAX="4"))
                sessions.append(s)
                await open_tabs(lab, s, url, i, HOME / "Downloads" / f"{t}-0.csv", 0)
                verify_desktop(lab.release, t, chrome=True)
            groups = [lab.observe(t) for t in threads]
            for step in range(4):
                await asyncio.gather(*(transact(lab, s, i, step) for i,s in enumerate(sessions)))
                catalog.verify(records, 4, step+1)
            order = ["editor", "chart"] if row["repeat"] < 2 else ["chart", "editor"]
            for phase in [*order, "background"]:
                row["phase"] = phase
                for i, s in enumerate(sessions):
                    if phase == "chart":
                        await rendered(lab, s)
                        await lab.ask(s,"assert sales.evaluate('document.hasFocus()')")
                    elif phase == "editor":
                        await lab.ask(s,"""notes.bring_to_front()
notes.get_by_label('Instructions').focus()
assert notes.evaluate('document.hasFocus() && document.activeElement.tagName === "TEXTAREA"')""")
                    else:
                        await lab.ask(s,"""assert 'galculator' in launch('galculator').lower()
assert 'galculator' in windows().splitlines()[0].lower()""")
                await observe(lab, threads, groups, row, phase)
                for i, s in enumerate(sessions):
                    facts = await lab.ask(s, """
assert not crashes and len(ctx.pages) == 3
log(notes.get_by_label('Instructions').input_value())
log(notes.evaluate('document.hasFocus()'), sales.evaluate('document.hasFocus()'))
log(p.locator('output').inner_text())""")
                    receipt = catalog.receipt(catalog.order(i,3))
                    focus = f"{phase=='editor'} {phase=='chart'}"
                    require(facts.splitlines() == [receipt,focus,receipt], "changed during idle")
                catalog.verify(records,4,4)
        for t in threads:
            lab.stop(t)


async def test(lab):
    revision, arm, repeat, _ = sys.argv[2:6]
    row = dict(revision=revision, arm=arm, repeat=int(repeat), runner=environment(),
               success=False, phase="open")
    start = time.monotonic()
    try:
        await exercise(lab, row)
        row.update(success=True, phase="done")
    except BaseException as exc:
        row["errors"] = [type(e).__name__ for e in leaves(exc)]
        raise
    finally:
        row["elapsed_ms"] = elapsed(start)
        with (RESULTS/"metrics.jsonl").open("a") as stream:
            print(json.dumps(row, separators=(",", ":")), file=stream)


if __name__ == "__main__":
    run_lab(test, "bench")

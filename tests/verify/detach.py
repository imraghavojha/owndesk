"""Account for the same active, unsaved Chrome tabs through an actual MCP disconnect."""
import asyncio
from contextlib import AsyncExitStack
import json
import sys
import time

from bench import environment, idle
from browser import open_tabs, rendered, transact
from browser_report import check_snapshot
from lab import HOME, RESULTS, elapsed, leaves, no_locks, require, run_lab
import meter
from runtime import DATA, token, verify_desktop
from tasks import catalog


async def exercise(lab, row, threads, url, records):
    n = len(threads)
    offset = 4 * int(row["returning"])

    def identity(thread, worker):
        address = verify_desktop(lab.release, thread, worker=worker, chrome=True)
        return (address, (DATA / token(thread) / "chrome/SingletonLock").readlink())

    async def sample(phase, connected):
        row["phase"] = phase
        snap, usage = await idle(lab, threads, groups)
        row[phase] = dict(snapshot=snap, idle=usage)
        p = snap["processes"]
        lab.event(phase, pss_kib=sum(snap["pss_kib"].values()), browser=p.get("chrome", 0),
                  worker=p.get("worker", 0), driver=p.get("playwright", 0), listener=p.get("handoff", 0))
        require(p["Xtigervnc"] == n == snap["breakdown"]["chrome.browser"]["count"]
                and snap["breakdown"]["chrome.renderer"]["count"] >= 3*n, "wrong desktop processes")
        require(all((d.get("handoff", 0) > 0) == (phase == "handoff") for d in snap["desktops"]), "listener")
        if connected:
            check_snapshot(snap, n)
        else:
            require(not any(p.get(role) for role in ("front", "worker", "playwright")), "agent left behind")
            for t in threads:
                no_locks(t)
        require(stable == [identity(t, connected) for t in threads], "Chrome or display replaced")

    async def connect(stack, t):
        return await stack.enter_async_context(lab.connect(t, AGENT_DESKTOP_MAX=str(n)))

    row["phase"] = "start"
    async with AsyncExitStack() as stack:
        sessions = []
        for i, t in enumerate(threads):
            client = await connect(stack, t)
            sessions.append(client)
            path = HOME / "Downloads" / f"{t}-{offset}.csv"
            await open_tabs(lab, client, url, i, path, offset)
        groups = [lab.observe(t) for t in threads]
        stable = [identity(t, True) for t in threads]
        row["phase"] = "orders"
        for step in range(offset, offset+4):
            await asyncio.gather(*(transact(lab, s, i, step) for i, s in enumerate(sessions)))
            catalog.verify(records, n, step+1)
        pending = [f"unfinished · 東京 {i} / {offset}" for i in range(n)]
        for i, s in enumerate(sessions):
            await rendered(lab, s)
            await lab.ask(s, f"""
notes.bring_to_front()
notes.get_by_label('Instructions').fill({pending[i]!r})
assert not crashes
""")
        await sample("connected", True)
        row["phase"] = "disconnect"
        start = time.monotonic()
    row["disconnect_ms"] = elapsed(start)
    await sample("detached", False)
    row["phase"] = "request"
    for t in threads:
        lab.command(t, "handoff", "synthetic", AGENT_DESKTOP_MAX=str(n))
        lab.command(t, "handoff-active")
    await sample("handoff", False)
    for t in threads:
        lab.command(t, "handoff-active")
        lab.command(t, "release")
    row["phase"] = "reconnect"
    row["reconnect_ms"] = []
    async with AsyncExitStack() as stack:
        for i, t in enumerate(threads):
            start = time.monotonic()
            s = await connect(stack, t)
            answer = await lab.ask(s, f"""
ctx = browser().context
assert len(ctx.pages) == 3
p, = (tab for tab in ctx.pages if tab.url == {url + '/'!r})
sales, = (tab for tab in ctx.pages if tab.url.startswith({url + '/sales?'!r}))
notes, = (tab for tab in ctx.pages if tab.url == {url + '/notes'!r})
crashes = []
for tab in [p, sales, notes]:
    tab.on('crash', lambda *_: crashes.append(True))
log(notes.get_by_label('Instructions').input_value())
log(p.locator('output').inner_text())
log(p.frame_locator('iframe').get_by_label('Region').input_value())
""")
            last = catalog.receipt(catalog.order(i, offset+3))
            require(answer.splitlines() == [pending[i], last, 'East'], "lost unsaved state")
            row["reconnect_ms"].append(elapsed(start))
            await rendered(lab, s)
            saved = await lab.ask(s, """
notes.reload()
notes.get_by_text('Ready').wait_for()
log(notes.get_by_label('Instructions').input_value())
assert not crashes
""")
            require(saved == last, "lost saved state")
        catalog.verify(records, n, offset+4)
        await sample("resumed", True)
    row["phase"] = "stop"
    for t in threads:
        lab.stop(t)


async def test(lab):
    rev, arm, repeat, _ = sys.argv[2:6]
    runner = environment()
    for count in (1, 2, 4):
        threads = [lab.new("web") for _ in range(count)]
        with catalog.shop() as (url, records):
            for returning in (False, True):
                row = dict(revision=rev, arm=arm, repeat=int(repeat), returning=returning, count=count,
                           runner=runner, success=False)
                try:
                    await exercise(lab, row, threads, url, records)
                    row.update(success=True, phase="done")
                except BaseException as exc:
                    row.update(errors=[type(e).__name__ for e in leaves(exc)])
                    raise
                finally:
                    with (RESULTS/"metrics.jsonl").open("a") as out:
                        print(json.dumps(row, separators=(",", ":")), file=out)


if __name__ == "__main__":
    run_lab(test, "bench")

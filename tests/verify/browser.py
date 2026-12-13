"""Sustained three-tab Chrome workload. Run only through ubuntu.sh in disposable accounts."""
import asyncio
from contextlib import AsyncExitStack, contextmanager
import json
import sys
import time

from bench import SETTLE, environment, idle
from lab import HOME, RESULTS, elapsed, require, run_lab, until
import meter
from browser_report import LIMITS, NO_SWAP, PLANS, QUIET, check_snapshot
from runtime import ctl, verify_desktop
from tasks import catalog, grade


# Branch-only one-factor screen. Full installed launch and compatibility
# comparisons are required separately before considering any option.
PAINT = {
    "control": [],
    "raster1": ["--num-raster-threads=1"],
    "raster2": ["--num-raster-threads=2"],
    "size": ["--js-flags=--optimize-for-size"],
    "saver": ["--js-flags=--memory-saver-mode"],
    "growth": ["--js-flags=--heap-growing-percent=15"],
    "small": ["--js-flags=--max-semi-space-size=1"],
    "medium": ["--js-flags=--max-semi-space-size=4"],
}
PLANS["study"] = ((1,), 10, 0)


def counters(group):
    psi = (group / "memory.pressure").read_text().splitlines()
    def limit(key):
        v = (group / key).read_text().strip()
        return None if v == "max" else int(v)

    stat = meter.fields(group / "memory.stat")
    return dict(meter.fields(group / "memory.events"), current=int((group / "memory.current").read_text()),
                limit=limit("memory.high"), swap_max=limit("memory.swap.max"),
                pgmajfault=stat["pgmajfault"], refault=stat["workingset_refault_file"],
                swap=int((group / "memory.swap.current").read_text()),
                some_us=int(psi[0].split("total=")[-1]), full_us=int(psi[1].split("total=")[-1]))


@contextmanager
def pressure(group, high, *, no_swap=False):
    if high is None:
        yield
        return
    # Apply the same reclaim threshold to the desktop slice on both releases.
    # Never modify the host, the hard caps or the user's other slices.
    name = "agent-desktops.slice"
    require(group.name == name and (group / "memory.high").read_text().strip() == "max", "unexpected threshold")
    reset = ["MemoryHigh=infinity"]
    try:
        if no_swap:
            # Lowering memory.high can reclaim synchronously. Disable swap first.
            require((group / "memory.swap.max").read_text().strip() == "max", "unexpected swap policy")
            reset.append("MemorySwapMax=infinity")
            ctl("set-property", "--runtime", name, "MemorySwapMax=0")
            require(int((group / "memory.swap.max").read_text()) == 0 and counters(group)["swap"] == 0,
                    "swap was already used")
        ctl("set-property", "--runtime", name, f"MemoryHigh={high}")
        require(int((group / "memory.high").read_text()) == high, "reclaim limit not active")
        yield
    finally:
        ctl("set-property", "--runtime", name, *reset)


async def open_tabs(lab, session, url, i, path, previous):
    # Keep the ordinary Python Playwright API, persistent references, worker, iframe and download.
    start = time.monotonic()
    response = await lab.ask(session, f"""
log('catalog-step 1')
p = browser()
p.set_default_timeout(12000)
ctx = p.context
crashes = []
p.goto({url + '/'!r})
assert p.locator('tbody tr').count() == 480
region = p.frame_locator('iframe').get_by_label('Region')
region.select_option('East')
assert region.input_value() == 'East'
log(p.locator('output').inner_text())
log('catalog-step 2')
sales = ctx.new_page()
sales.goto({url + '/sales?' + path.stem!r})
sales.get_by_text('{sum(10+(n*37)%379 for n in range(100))} orders').wait_for()
log('catalog-step 3')
sales.get_by_role('link', name='Download sales').click()
notes = ctx.new_page()
notes.goto({url + '/notes'!r})
notes.get_by_text('Ready').wait_for()
log('draft=' + notes.get_by_label('Instructions').input_value())
for tab in [p, sales, notes]:
    tab.on('crash', lambda *_: crashes.append(True))
log(len(ctx.pages))
""")
    last = catalog.receipt(catalog.order(i, previous-1)) if previous else ""
    require(response.splitlines() == ["catalog-step 1", last or "New profile", "catalog-step 2",
                                      "catalog-step 3", "draft=" + last, "3"], "profile state / tabs")
    # no_defaults keeps the browser's download manager. Check the actual finished file.
    await until(path.is_file)
    grade.need(not path.is_symlink() and path.read_bytes() == catalog.sales().encode())
    return elapsed(start)


async def transact(lab, session, i, step):
    order = catalog.order(i, step)
    start = time.monotonic()
    answer = await lab.ask(session, f"""
assert not crashes and len(ctx.pages) == 3
p.bring_to_front()
search = p.get_by_label('Find item')
search.fill({order["sku"]!r})
assert 'Order {order["sku"]}' in p.locator('table').aria_snapshot()
p.get_by_role('button', name='Order {order["sku"]}').click()
dialog = p.get_by_role("dialog")
dialog.get_by_label("Quantity").fill({order['units']!r})
dialog.get_by_label("Memo").fill({order["memo"]!r})
dialog.get_by_role("button", name="Submit order").click()
dialog.wait_for(state='hidden')
result = p.locator('output').inner_text()
log(result)
notes.bring_to_front()
notes.get_by_label('Instructions').fill(result)
notes.get_by_role('button', name='Save draft').click()
notes.get_by_text('Stored ' + result, exact=True).wait_for()
log(notes.get_by_label('Instructions').input_value())
assert not crashes
""")
    require(answer.splitlines() == [catalog.receipt(order)] * 2, "wrong receipt or draft")
    return elapsed(start)


async def rendered(lab, session):
    # A page-side assertion alone cannot prove a rendered chart survived a tab switch.
    _, frame = await lab.ask(session, """
sales.bring_to_front()
assert not crashes and len(ctx.pages) == 3
deadline = time.monotonic() + 5
while pyautogui.pixel(150, 300) != (5,120,106):
    if time.monotonic() > deadline:
        raise AssertionError('chart not visible')
    time.sleep(.025)
view(0)
""", image=True)
    colors = frame.convert("RGB").getcolors(1280*800)
    require(sum(n for n, rgb in colors if rgb == (5, 120, 106)) > 120000, "wrong chart")


async def workload(lab, row, threads, url, records):
    n = len(threads)
    plan = row["plan"]
    _, steps, period = PLANS[plan]
    previous = steps if row["returning"] else 0
    row.update(steps=steps, interval=period, settle_s=SETTLE, disk_before=meter.disk(threads), host_before=meter.memory(),
               phase="start", checkpoints=[], work_ms=[])
    meter.counters()
    async with AsyncExitStack() as stack:
        sessions = []
        starts = []
        cpu = meter.cpu()
        for i, t in enumerate(threads):
            first = time.monotonic()
            connection = lab.connect(t, desktop_scope=plan == "budget", AGENT_DESKTOP_MAX=str(n))
            session = await stack.enter_async_context(connection)
            sessions.append(session)
            if plan == "study":
                opts = PAINT[row["trial"]] + ["about:blank"]
                info = await lab.ask(session, f"log(launch('chrome', *{opts!r}))")
                require("chrome" in info.lower() and "[focused]" in info, "wrong browser")
                row["manual_ms"] = elapsed(first)
            path = HOME / "Downloads" / f"{t}-{previous}.csv"
            require(not path.exists(), "old download")
            tabs = await open_tabs(lab, session, url, i, path, previous)
            starts.append(dict(cold_ms=elapsed(first), tabs_ms=tabs))
        row.update(start_cpu_s=meter.cpu()-cpu, starts=starts, phase="identity")
        groups = [lab.observe(t) for t in threads]
        for t in threads:
            verify_desktop(lab.release, t, chrome=True)
        pool = groups[0].parent
        before = counters(pool)
        require(not meter.DRIVER.is_relative_to(pool), "test controller inside desktop pool")
        row.update(before=before, high=LIMITS.get(plan))
        with pressure(pool, row["high"], no_swap=plan in NO_SWAP):
            row["phase"] = "settle"
            snap, row["idle"] = await idle(lab, threads, groups)
            row["settled"] = snap
            check_snapshot(snap, n)
            row.update(phase="trace")
            start = time.monotonic()
            cpu = meter.cpu()
            for step in range(steps):
                if period:
                    await asyncio.sleep(max(0, start+period*step-time.monotonic()))
                ack = await asyncio.gather(*(transact(lab, s, i, step+previous) for i, s in enumerate(sessions)))
                row["work_ms"].extend(ack)
                catalog.verify(records, n, step+1+previous)
                if step in {0, steps-1} or (period and step % 12 == 0):
                    for s in sessions:
                        await rendered(lab, s)
                    point = dict(step=step, ms=elapsed(start))
                    row["checkpoints"].append(point)
                    if period and step and step % 24 == 0:
                        # XFCE's configuration daemon exits on inactivity. Check
                        # its real D-Bus reactivation and count it at the sample,
                        # preserving the pre-query inventory and resource peak.
                        before_query = meter.snapshot(threads, groups)
                        point.update(before_query=before_query["processes"],
                                     before_query_peak=before_query["slice_peak_bytes"])
                        for t, s in zip(threads, sessions):
                            verify_desktop(lab.release, t, chrome=True)
                            await lab.ask(s, """assert '[focused]' in windows()
assert subprocess.check_output(["xfconf-query","-c","xfwm4","-l"])""")
                        point["queries"] = len(sessions)
                    check = meter.snapshot(threads, groups)
                    status = counters(pool)
                    point.update(snapshot=check, memory=status)
                    check_snapshot(check, n)
                    lab.event("browser", step=step, desktops=n, pss_kib=sum(check["pss_kib"].values()),
                              pressure=status["high"]-before["high"])
            row["trace"] = meter.interval(snap, check, meter.cpu()-cpu, time.monotonic()-start)
            # Account for deferred CPU and collection separately. Leave the
            # pages, Python variables, driver and existing pressure in place.
            row["phase"] = "quiet"
            start = time.monotonic()
            cpu = meter.cpu()
            await asyncio.sleep(QUIET)
            end = meter.cpu()
            duration = time.monotonic() - start
            retained = meter.snapshot(threads, groups)
            check_snapshot(retained, n)
            row.update(retained=retained, quiet=meter.interval(check, retained, end-cpu, duration))
            row["phase"] = "state"
            for i, s in enumerate(sessions):
                value = await lab.ask(s, """
notes.reload()
notes.get_by_text("Ready").wait_for()
log(notes.get_by_label("Instructions").input_value())
p.reload()
log(p.locator('output').inner_text())
log('ok' if not crashes and len(ctx.pages) == 3 else 'lost')
""")
                last = catalog.receipt(catalog.order(i, previous+steps-1))
                require(value.splitlines() == [last, last, "ok"], "lost browser state")
            after = counters(pool)
            row.update(after=after, service=[meter.service(g) for g in groups], orders=n*steps,
                       disk_running=meter.disk(threads))
            require(after["oom"] == before["oom"] and after["oom_kill"] == before["oom_kill"], "OOM")
            if plan in LIMITS:
                require(after["high"] > before["high"] and after["some_us"] > before["some_us"], "no pressure")
        row["phase"] = "teardown"
        closing = time.monotonic()
        teardown_cpu = meter.cpu()
    row["disconnect_ms"] = elapsed(closing)
    row["stop_ms"] = []
    for thread in threads:
        start = time.monotonic()
        lab.stop(thread)
        row["stop_ms"].append(elapsed(start))
    row.update(teardown_cpu_s=meter.cpu()-teardown_cpu, teardown_peak_bytes=meter.counters()["slice_peak_bytes"],
               disk_after=meter.disk(threads), host_after=meter.memory(), phase="done")


async def test(lab):
    revision, arm, repeat, plan = sys.argv[2:6]
    runner = environment()
    if plan == "study":
        trials = list(PAINT) if arm == "B" else ["control"]
        if int(repeat) >= 2:
            trials.reverse()
    else:
        trials = [None]
    for n in PLANS[plan][0]:
        for trial in trials:
            threads = [lab.new("web") for _ in range(n)]
            with catalog.shop() as (url, records):
                for returning in (False, True) if plan == "web" else (False,):
                    row = dict(revision=revision, arm=arm, repeat=int(repeat), plan=plan, count=n,
                               trial=trial, returning=returning, runner=runner, success=False)
                    start = time.monotonic()
                    initial = meter.cpu()
                    try:
                        await workload(lab, row, threads, url, records)
                        row["success"] = True
                    except BaseException as exc:
                        from lab import leaves
                        row["failures"] = [type(e).__name__ for e in leaves(exc)]
                        raise
                    finally:
                        row.update(lifecycle_cpu_s=meter.cpu()-initial, elapsed_ms=elapsed(start))
                        with (RESULTS / "browser.jsonl").open("a") as log:
                            print(json.dumps(row, separators=(",", ":")), file=log)


if __name__ == "__main__":
    run_lab(test, "browser")

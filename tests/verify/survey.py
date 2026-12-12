"""Trial switches on disposable installations. This branch is for diagnosis only."""
import asyncio
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import time

from bench import environment
from browser import open_tabs, rendered, transact
from lab import HOME, RESULTS, elapsed, require, run_lab
import meter
from runtime import verify_desktop
from tasks import catalog

DEFAULTS = "--disable-features=ChromeWhatsNewUI,SpareRendererForSitePerProcess,OptimizationHints,"
FLAGS = {
    "control": [],
    "site": ["--process-per-site"],
    "no-components": ["--disable-component-extensions-with-background-pages"],
    "no-default-apps": ["--disable-default-apps"],
    "component-floor": ["--disable-default-apps","--disable-component-extensions-with-background-pages"],
}
DRIVER = {
    "driver-no-jit": "--jitless",
    "driver-lite": "--lite-mode",
    "driver-compact": "--optimize-for-size",
    "driver-saver": "--memory-saver-mode",
    "driver-pool": "--v8-pool-size=1",
}

CDP = """
from collections import Counter
from urllib.parse import urlsplit
import re
import json
def targets():
    cdp = p.context.browser.new_browser_cdp_session()
    parts = Counter()
    for t in cdp.send('Target.getTargets', {'filter':[{}]})['targetInfos']:
        url = urlsplit(t['url'])
        if url.scheme in ('chrome', 'chrome-untrusted'):
            tag = url.hostname if re.fullmatch('[a-z-]{2,44}', url.hostname or '') else 'internal'
        elif url.scheme == 'chrome-extension' and re.fullmatch('[a-p]{32}', url.hostname or ''):
            # Built-in components on a pristine CI profile. Never record paths.
            tag = 'bundle-' + url.hostname + '-' + t['type']
        elif url.scheme in ('http','data','about','chrome-extension','devtools'):
            tag = url.scheme
        else:
            tag = 'other'
        parts[tag] += 1
    cdp.detach()
    log(json.dumps(parts))
targets()
"""


@contextmanager
def trial(setting):
    if setting in DRIVER:
        node, = Path(sys.executable).parents[1].glob("lib/python*/site-packages/playwright/driver/node")
        wrapper = HOME/"trial-node"
        wrapper.write_text(f'#!/bin/sh\nexec "{node}" {DRIVER[setting]} "$@"\n')
        wrapper.chmod(0o700)
        os.environ["PLAYWRIGHT_NODEJS_PATH"] = str(wrapper)
    try:
        yield
    finally:
        os.environ.pop("PLAYWRIGHT_NODEJS_PATH", None)


async def one(lab, setting, row):
    t = lab.new("web")
    args = [*FLAGS.get(setting, []), "about:blank"]
    row["phase"] = "spawn"
    cpu = meter.cpu()
    start = time.monotonic()
    with catalog.shop() as (url, orders), trial(setting):
        async with lab.connect(t) as session:
            reply = await lab.ask(session, f"log(launch('chrome', *{args!r}))")
            row.update(cold_ms=elapsed(start), spawn_cpu=meter.cpu()-cpu)
            require("chrome" in reply.lower() and "[focused]" in reply, "launch")
            group = lab.observe(t)
            verify_desktop(lab.release, t, chrome=True)
            await asyncio.sleep(6)
            row["solo"] = meter.snapshot([t], [group])
            require(row["solo"]["processes"].get("playwright", 0) == 0, "early driver")
            row["phase"] = "driver"
            start = time.monotonic()
            cpu = meter.cpu()
            require(await lab.ask(session, "p=browser();log(p.url)") == "about:blank", "wrong page")
            row.update(connect_ms=elapsed(start), connect_cpu=meter.cpu()-cpu)
            row["targets"] = json.loads(await lab.ask(session, CDP))
            await asyncio.sleep(2)
            row["attached"] = meter.snapshot([t], [group])
            row["phase"] = "tabs"
            path = HOME / "Downloads" / f"{t}-0.csv"
            row["tab_ms"] = await open_tabs(lab, session, url, 0, path, 0)
            row["tab_targets"] = json.loads(await lab.ask(session, "targets()"))
            await asyncio.sleep(5)
            row["tabs"] = meter.snapshot([t], [group])
            row["phase"] = "work"
            start = time.monotonic()
            cpu = meter.cpu()
            for step in range(10):
                await transact(lab, session, 0, step)
            catalog.verify(orders, 1, 10)
            await rendered(lab, session)
            end = meter.cpu()
            seconds = time.monotonic()-start
            post = meter.snapshot([t], [group])
            row["trace"] = meter.interval(row["tabs"], post, end-cpu, seconds)
            row["post"] = post
            row["service"] = meter.service(group)
            require(not row["service"]["events"]["oom_kill"], "OOM")
            row["phase"] = "crash"
            # Kill exactly the synthetic chart tab's renderer. Leave an unsaved
            # edit on another same-site tab and verify it survives intact.
            outcome = await lab.ask(session, """
notes.get_by_label('Instructions').fill('pending amendment')
events = []
before = ctx.browser.new_browser_cdp_session()
cache = {}
before.on('Target.targetCrashed', lambda e: cache.update(crashes=cache.get('crashes',0)+1))
before.send('Target.setDiscoverTargets',{'discover':True})
for index, tab in enumerate([p, sales, notes]):
    tab.on('crash', lambda t, i=index: events.append(i))
try:
    sales.goto("chrome://kill",timeout=3000)
except Exception:
    pass
for _ in range(80):
    if 1 in events:
        break
    try:
        before.send("Browser.getVersion")
    except Exception:
        pass
    time.sleep(.05)
alive = False
try:
    alive = notes.get_by_label('Instructions').input_value(timeout=2000) == 'pending amendment'
except Exception:
    pass
visible = False
try:
    visible = sales.get_by_text("Download sales").is_visible(timeout=500)
except Exception:
    pass
log(json.dumps([events, alive, visible, len(crashes), cache.get('crashes',0)]))
""")
            events, alive, visible, seen, count = json.loads(outcome)
            row.update(crashed=events, survived=alive, visible=visible, seen=seen, cdp=count)
            require(not visible and events == [1] and alive, "collateral crash")
            row["phase"] = "stop"
        lab.stop(t)
    lab.event(setting, solo=sum(row["solo"]["pss_kib"].values()), full=sum(post["pss_kib"].values()))
    row.update(success=True, phase="done")


async def test(lab):
    revision, arm, repeat, plan = sys.argv[2:6]
    settings = list(FLAGS) if plan == "switches" else ["control", *DRIVER]
    if arm == "A":
        settings = ["control"]
    if int(repeat) >= 2:
        settings.reverse()
    runner = environment()
    failures = 0
    for setting in settings:
        row = dict(revision=revision, arm=arm, repeat=int(repeat), trial=setting, runner=runner, success=False)
        try:
            await one(lab, setting, row)
        except Exception as exc:
            failures += 1
            from lab import leaves
            row.update(failures=[type(e).__name__ for e in leaves(exc)])
            lab.event(setting+"-failure", stage=["spawn","driver","tabs","work","crash","stop"].index(row["phase"]))
            lab.cleanup()
        finally:
            with (RESULTS/"browser.jsonl").open("a") as output:
                print(json.dumps(row, separators=(",", ":")), file=output)
    require(not failures, "failed survey")


if __name__ == "__main__":
    run_lab(test, "survey")

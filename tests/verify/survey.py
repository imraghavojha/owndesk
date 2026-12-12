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
    "no-components": ["--disable-component-extensions-with-background-pages"],
    "no-default-apps": ["--disable-default-apps"],
    "component-floor": ["--disable-default-apps","--disable-component-extensions-with-background-pages"],
}
DRIVER = {
    "driver-cache": "",
    "driver-reducer": "--memory-reducer-for-small-heaps --gc-memory-reducer-start-delay-ms=1500 --memory-reducer-delay-ms=1500",
    "driver-gc": "--single-threaded-gc",
    "driver-nosnapshot": "--no-node-snapshot",
    "driver-small": "--max-semi-space-size=1",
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
        prefix = f'export NODE_COMPILE_CACHE={HOME}/driver-cache\n' if setting == "driver-cache" else ""
        wrapper.write_text(f'#!/bin/sh\n{prefix}exec "{node}" {DRIVER[setting]} "$@"\n')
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
            await asyncio.sleep(37)
            row["later"] = meter.snapshot([t],[group])
            row["idle"] = meter.interval(post, row["later"], meter.cpu()-end, time.monotonic()-start-seconds)
            row["phase"] = "component"
            from content import verify
            await verify(lab,session,row,url)
            row["phase"] = "stop"
        lab.stop(t)
        row["cache_bytes"] = sum(p.stat().st_size for p in (HOME/"driver-cache").rglob("*") if p.is_file())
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
            lab.event(setting+"-failure", stage=["spawn","driver","tabs","work","component","service-worker","pdf","stop"].index(row["phase"]))
            lab.cleanup()
        finally:
            with (RESULTS/"browser.jsonl").open("a") as output:
                print(json.dumps(row, separators=(",", ":")), file=output)
    require(not failures, "failed survey")


if __name__ == "__main__":
    run_lab(test, "survey")

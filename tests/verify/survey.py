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
    "small-cache": [DEFAULTS + "PartitionAllocLargeThreadCacheSize"],
    "sort": ["--enable-features=PartitionAllocSortActiveSlotSpans"],
    "reclaim": ["--enable-features=PartitionAllocMemoryReclaimer:interval/2s"],
    "adaptive": ["--enable-features=PartitionAllocAdaptiveMemoryReclaimInterval"],
    "reducer6": ["--js-flags=--gc-memory-reducer-start-delay-ms=6000"],
    "reducer10": ["--js-flags=--gc-memory-reducer-start-delay-ms=10000"],
    "v8-limit": ["--js-flags=--memory-reducer-limit-based"],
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
    args = [*(["--force-renderer-accessibility"] if row["arm"]=="B" and setting!="auto" else []),*FLAGS.get(setting, []), "about:blank"]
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
            await asyncio.sleep(22)
            row["rested"] = meter.snapshot([t], [group])
            row["service"] = meter.service(group)
            require(not row["service"]["events"]["oom_kill"], "OOM")
            row["phase"] = "component"
            probe=Path(__file__).with_name("ax_read.py")
            row["accessibility"] = []
            await lab.ask(session,"notes.bring_to_front();notes.get_by_label('Instructions').focus()")
            for attempt in range(2):
                data=await lab.ask(session,f"""
import json
u=ui(max_lines=250)
a=json.loads(subprocess.check_output(['/usr/bin/python3','-BI',{str(probe)!r},{str(lab.release)!r}],timeout=9))
a.update(lines=len(u.splitlines()), prompt='Instructions' in u, button='Save draft' in u, address='Address and search' in u)
log(json.dumps(a))
""")
                row["accessibility"].append(json.loads(data))
                await asyncio.sleep(.5)
            row["after_read"]=meter.snapshot([t],[group])
            from content import verify
            await verify(lab,session,row,url)
            require(all(x["notes"] and x["save"] for x in row["accessibility"]), "missing form controls")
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
            lab.event(setting+"-failure", stage=["spawn","driver","tabs","work","component","service-worker","pdf","stop"].index(row["phase"]))
            lab.cleanup()
        finally:
            with (RESULTS/"browser.jsonl").open("a") as output:
                print(json.dumps(row, separators=(",", ":")), file=output)
    # Look up switch/feature names after all measurements. A command line
    # alone does not establish feature support or a measurable effect.
    import mmap
    with open("/opt/google/chrome/chrome","rb") as binary, mmap.mmap(binary.fileno(), 0, access=mmap.ACCESS_READ) as data:
        names = [b"PartitionAllocLargeThreadCacheSize",b"PartitionAllocSortActiveSlotSpans",
                 b"PartitionAllocMemoryReclaimer",b"PartitionAllocAdaptiveMemoryReclaimInterval",
                 b"gc-memory-reducer-start-delay-ms",b"memory-reducer-limit-based"]
        lab.event("available", **{f"item{i}":int(data.find(k) >= 0) for i,k in enumerate(names)})
    require(not failures, "failed survey")


if __name__ == "__main__":
    run_lab(test, "survey")

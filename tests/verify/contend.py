"""Branch-only comparison of repeated concurrent, verified text reads."""
import asyncio
from contextlib import AsyncExitStack
import json
import sys
import time

from bench import action, environment, first
from isolation import COLORS
from lab import HOME, RESULTS, elapsed, is_active, require, run_lab
import meter
from runtime import verify_desktop


async def writers(lab, threads, sessions, row):
    pending = lab.new("pending")
    t = threads[-1]
    counts = [0]*(len(threads)-1)
    done = asyncio.Event()

    async def read(i):
        while not done.is_set():
            counts[i] += 1
            expected = f"{COLORS[i]} {counts[i]+24} No app windows."
            await action(lab, sessions[i], "index += 1; log(label, index, windows())", expected)

    async def command(name, *args, thread=t):
        start = time.monotonic()
        await asyncio.to_thread(lab.command, thread, name, *args, AGENT_DESKTOP_MAX="8", timeout=25)
        row.setdefault(name, []).append(elapsed(start))

    async with asyncio.TaskGroup() as group:
        for i in range(len(counts)):
            group.create_task(read(i))
        try:
            await asyncio.sleep(.4)
            for _ in range(5):
                await command("status")
            await command("handoff", "synthetic")
            lab.command(t, "handoff-active")
            require("release" in await lab.ask(sessions[-1], "index=0", error=True), "input during takeover")
            await command("release")
            require(await lab.ask(sessions[-1], "log(index)") == "24", "input changed")
            await command("stop")
            await command("start", "--wait", "15", thread=pending)
            verify_desktop(lab.release, pending, worker=False)
            lab.observe(pending)
            for _ in range(5):
                await command("status", thread=pending)
            require(all(is_active(x) for x in threads[:-1]+[pending]), "active eviction")
        finally:
            done.set()
    require(min(counts) > 1, "readers did not run")
    row["counts"] = counts
    lab.stop(pending)


async def run(lab):
    revision, arm, repeat, plan = sys.argv[2:6]
    runner = environment()
    for n in (1, 2, 4, 8):
        row = dict(revision=revision, arm=arm, repeat=int(repeat), plan=plan, runner=runner,
                   count=n, success=False, latency=[], wall=[], costs=[])
        threads = [lab.new("concurrent") for _ in range(n)]
        try:
            async with AsyncExitStack() as stack:
                sessions, groups = [], []
                for t, color in zip(threads, COLORS):
                    s, _ = await first(lab, stack, t, "idle", n, color, HOME/(t+".txt"))
                    verify_desktop(lab.release, t)
                    groups.append(lab.observe(t))
                    sessions.append(s)
                    require(await lab.ask(s, f"label={color!r}; index=0; log(label)") == color, "setup")
                await asyncio.sleep(6)
                for i in range(24):
                    code = "index += 1; log(label, index, windows())"
                    cpu = meter.cpu()
                    start = time.monotonic()
                    tasks = [action(lab, s, code, f"{color} {i+1} No app windows.") for s, color in zip(sessions, COLORS)]
                    row["latency"].extend(await asyncio.gather(*tasks))
                    row["wall"].append(elapsed(start))
                    row["costs"].append(meter.cpu() - cpu)
                row["kib"] = meter.snapshot(threads, groups)["pss_kib"]
                if n == 8:
                    await writers(lab, threads, sessions, row)
            for t in threads:
                lab.stop(t)
            row["success"] = True
        finally:
            with (RESULTS/"metrics.jsonl").open("a") as stream:
                print(json.dumps(row, separators=(",", ":")), file=stream)


if __name__ == "__main__":
    run_lab(run, "bench")

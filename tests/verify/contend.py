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
    period = .14 if row["repeat"] < 2 else .08
    base = time.monotonic()
    cpu = meter.cpu()
    row.update(read_ms=[], lag_ms=[], period=period)

    async def read(i):
        for index in range(80):
            expected = f"{COLORS[i]} {index+25} No app windows."
            start = base + period*(index + i/7)
            await asyncio.sleep(max(0, start - time.monotonic()))
            row["lag_ms"].append(elapsed(start))
            ms = await action(lab, sessions[i], "index += 1; log(label, index, windows())", expected)
            row["read_ms"].append(ms)
            counts[i] += 1

    async def command(name, *args, thread=t):
        start = time.monotonic()
        await asyncio.to_thread(lab.command, thread, name, *args, AGENT_DESKTOP_MAX="8", timeout=25)
        row.setdefault(name, []).append(elapsed(start))

    async with asyncio.TaskGroup() as group:
        for i in range(len(counts)):
            group.create_task(read(i))
        for index in range(5):
            await asyncio.sleep(max(0,base+.4+index*.12-time.monotonic()))
            await command("status")
        await asyncio.sleep(max(0,base+1-time.monotonic()))
        await command("handoff", "synthetic")
        lab.command(t, "handoff-active")
        require("release" in await lab.ask(sessions[-1], "index=0", error=True), "input during takeover")
        await command("release")
        require(await lab.ask(sessions[-1], "log(index)") == "24", "input changed")
        await asyncio.sleep(max(0,base+2.2-time.monotonic()))
        await command("stop")
        await asyncio.sleep(max(0,base+2.8-time.monotonic()))
        row["start_index"] = sum(counts)
        await command("start", "--wait", "15", thread=pending)
        row["ready_index"] = sum(counts)
        verify_desktop(lab.release, pending, worker=False)
        lab.observe(pending)
        for index in range(5):
            await asyncio.sleep(max(0,base+4.8+index*.12-time.monotonic()))
            await command("status", thread=pending)
    require(counts == [80]*7 and row["start_index"] < row["ready_index"], "no overlap")
    require(all(is_active(x) for x in threads[:-1]+[pending]), "active eviction")
    row["writer_cpu"] = meter.cpu()-cpu
    row["writer_time"] = elapsed(base)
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

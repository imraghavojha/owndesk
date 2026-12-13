"""Branch-only comparison of repeated concurrent, verified text reads."""
import asyncio
from contextlib import AsyncExitStack
import json
import sys
import time

from bench import action, environment, first
from isolation import COLORS
from lab import HOME, RESULTS, elapsed, require, run_lab
import meter
from runtime import verify_desktop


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
            for t in threads:
                lab.stop(t)
            row["success"] = True
        finally:
            with (RESULTS/"metrics.jsonl").open("a") as stream:
                print(json.dumps(row, separators=(",", ":")), file=stream)


if __name__ == "__main__":
    run_lab(run, "bench")

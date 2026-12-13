"""Diagnostic startup trials. Compare GTK visual selection to GTK's own fresh probe."""
from contextlib import AsyncExitStack
import json
from pathlib import Path
import sys
import time

from bench import environment, first
from isolation import COLORS
from lab import HOME, RESULTS, elapsed, require, run_lab
import meter
from runtime import properties, unit, verify_desktop

PROBE = str(Path(__file__).with_name("graphics.py"))


async def test(lab):
    revision, arm, repeat = sys.argv[2:5]
    runner = environment()
    for index in range(4):
        t = lab.new("startup")
        for returning in (False,True):
            row = dict(revision=revision, arm=arm, repeat=int(repeat), returning=returning,
                       runner=runner, index=index, success=False)
            with (RESULTS/"startup.jsonl").open("a") as f:
                try:
                    async with AsyncExitStack() as stack:
                        start = time.monotonic()
                        cpu = meter.cpu()
                        session, stamps = await first(lab, stack, t, "idle", 1, COLORS[0], HOME/(t+".txt"))
                        row.update(stamps, ms=elapsed(start), cpu=meter.cpu()-cpu)
                        stamps = properties(unit(t),"ActiveEnterTimestampMonotonic","InactiveExitTimestampMonotonic")
                        row["activation"] = (int(stamps["ActiveEnterTimestampMonotonic"])-
                                             int(stamps["InactiveExitTimestampMonotonic"]))/1000
                        verify_desktop(lab.release,t)
                        group = lab.observe(t)
                        row["before_probe"] = meter.snapshot([t],[group])
                        begin = time.monotonic()
                        start_cpu = meter.cpu()
                        for _ in range(16):
                            result = lab.command(t, "status")
                            require(result.startswith("DISPLAY=:") and t in result, "incorrect status")
                        row["status_ms"] = elapsed(begin)/16
                        row["status_cpu_ms"] = 1000 * (meter.cpu() - start_cpu)/16
                        # Only after delivery of the first correct state, inspect
                        # visual IDs, create real application GL and recompute
                        # the default GTK probe from scratch on this display.
                        output = await lab.ask(session, f"""
import json, os, re
assert not any(k in os.environ for k in ("LIBGL_ALWAYS_INDIRECT","GALLIUM_DRIVER","MESA_LOADER_DRIVER_OVERRIDE"))
def visuals():
    text = subprocess.check_output(["xprop","-root","GDK_VISUALS"], text=True)
    return list(map(int,re.findall('[0-9]+',text.partition('=')[2])))
initial = visuals()
gl = json.loads(subprocess.check_output(['/usr/bin/python3','-IB',{PROBE!r}],
                                         stderr=subprocess.PIPE,text=True,timeout=20))
subprocess.run(["xprop","-root","-remove","GDK_VISUALS"], check=True)
assert not visuals()
subprocess.run(["xfce4-session","--version"], capture_output=True, check=True,timeout=20)
log(json.dumps(dict(initial=initial, computed=visuals(), gl=gl)))
""")
                        row.update(json.loads(output))
                        require(row["initial"]==row["computed"] and len(set(row["initial"]))==2, "different GTK visuals")
                        require(row["gl"]["size"] == [1280,800], "screen size")
                    lab.stop(t)
                    row.update(success=True)
                    lab.event("startup", returning=int(returning), cold_ms=round(row["ms"]), cpu=row["cpu"])
                finally:
                    print(json.dumps(row),file=f)


if __name__=="__main__":
    run_lab(test,"startup")

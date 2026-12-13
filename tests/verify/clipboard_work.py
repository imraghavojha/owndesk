"""Measure the clipboard owner after a real Chrome rich copy and repeated Unicode pastes."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
import subprocess
import sys
import time

from bench import environment, idle
from lab import RESULTS, elapsed, leaves, no_locks, require, run_lab, runtime
import meter
from runtime import verify_desktop


def read(display, thread):
    env = dict(os.environ, DISPLAY=display, XAUTHORITY=str(runtime(thread) / "Xauthority"))

    def get(name):
        return subprocess.check_output(["xclip", "-o", "-selection", "clipboard", "-target", name],
                                       stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=5)
    keys = set(get("TARGETS").decode().splitlines())
    skip = {"TIMESTAMP", "TARGETS", "MULTIPLE", "SAVE_TARGETS", "INCR",
            "DELETE", "INSERT_SELECTION", "INSERT_PROPERTY"}
    return {name: get(name) for name in sorted(keys - skip)}


async def exercise(lab, row):
    n = row["count"]
    threads = [lab.new("clip") for _ in range(n)]
    desktop = []
    sessions = []
    before = []
    groups = []

    def grade():
        for t, display, snapshot in zip(threads, desktop, before):
            current = read(display, t)
            # GTK can also advertise additional text conversions.
            require(all(current.get(k) == v for k, v in snapshot.items()), "wrong clipboard")

    async def sample(phase, connected):
        row["phase"] = phase
        snap, usage = await idle(lab, threads, groups)
        row[phase] = dict(snapshot=snap, idle=usage)
        counts = snap["processes"]
        lab.event(phase, pss=sum(snap["pss_kib"].values()), held=snap["pss_kib"].get("clipboard", 0),
                  owners=counts.get("clipboard", 0))
        require(counts["Xtigervnc"] == n == snap["breakdown"]["chrome.browser"]["count"], "wrong browser count")
        require(counts.get("clipboard", 0) == (0 if phase=="copied" else n), "missing or leaked clipboard")
        for k in ["front", "worker", "playwright"]:
            require(counts.get(k, 0) == (n if connected else 0), "unexpected agent")
        grade()

    row["phase"] = "start"
    async with AsyncExitStack() as stack:
        for i, t in enumerate(threads):
            session = await stack.enter_async_context(lab.connect(t, AGENT_DESKTOP_MAX=str(n)))
            sessions.append(session)
            text = f"Shipment · 東京 {i}"
            await lab.ask(session, f"""
p = browser()
p.set_content('<div contenteditable="true"><strong>{text}</strong></div><textarea></textarea>')
p.bring_to_front()
origin = p.locator('div')
origin.focus()
origin.press('Control+a')
origin.press('Control+c')
target = p.locator('textarea')
target.focus()
""")
            display, _ = verify_desktop(lab.release, t, chrome=True)
            groups.append(lab.observe(t))
            desktop.append(display)
            snapshot = read(display, t)
            lab.event("formats", n=len(snapshot), plain=int(snapshot.get("UTF8_STRING")==text.encode()),
                      html=int(b"<strong" in snapshot.get("text/html", b"")))
            require(snapshot.get("UTF8_STRING")==text.encode() and b"<strong" in snapshot.get("text/html", b""),
                    "missing rich clipboard")
            before.append(snapshot)
        await sample("copied", True)
        row["phase"] = "paste"
        row["times"] = []
        cpu = meter.cpu()
        for step in range(6):
            async def paste(s, i):
                expected = f"Édition {i} 行 {step}"
                start = time.monotonic()
                result = await lab.ask(s, f"""
target.fill('')
target.focus()
paste_text({expected!r})
log(target.input_value())
""")
                require(result == expected, "wrong input")
                return elapsed(start)
            row["times"].extend(await asyncio.gather(*(paste(s, i) for i,s in enumerate(sessions))))
            grade()
        row["trace_cpu_s"] = meter.cpu() - cpu
        await sample("pasted", True)
        row["phase"] = "disconnect"
    await sample("detached", False)
    for t, display in zip(threads, desktop):
        require(verify_desktop(lab.release, t, chrome=True, worker=False)[0] == display, "new display")
        no_locks(t)
    row["phase"] = "stop"
    for t in threads:
        lab.stop(t)


async def test(lab):
    rev, arm, repeat, _ = sys.argv[2:6]
    runner = environment()
    for count in (1,2,4):
        row = dict(revision=rev, arm=arm, repeat=int(repeat), count=count,
                   runner=runner, success=False)
        try:
            await exercise(lab, row)
            row.update(success=True, phase="done")
        except BaseException as exc:
            row.update(errors=[type(e).__name__ for e in leaves(exc)])
            raise
        finally:
            with (RESULTS/"metrics.jsonl").open("a") as out:
                print(json.dumps(row, separators=(",", ":")), file=out)


if __name__ == "__main__":
    run_lab(test, "bench")

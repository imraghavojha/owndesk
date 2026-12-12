"""Same runner, same installed path, no model. Emit numeric raw samples even on failure."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from urllib.parse import quote

from PIL import Image

from isolation import COLORS, PROBE, rgb
from lab import HOME, RESULTS, elapsed, is_active, require, run_lab
import meter
from runtime import properties, unit, verify_desktop

SETTLE = 6
IDLE = 8
TRACE = "bcdefg"


def wait_for_color(color, odd):
    expected = tuple(c ^ (255 if odd else 0) for c in rgb(color))
    return f"""
limit = time.monotonic() + 4
while pyautogui.pixel(640, 450) != {expected!r}:
    if time.monotonic() >= limit:
        raise TimeoutError('no acknowledged input')
    time.sleep(.01)
log("ack")"""


def web(color):
    alternate = "".join(f"{c ^ 255:02x}" for c in rgb(color))
    html = f"""<!doctype html><title>Bench</title><body style="background:#{color}">
<input autofocus oninput="document.body.style.background=this.value.length%2?'#{alternate}':'#{color}'">"""
    return "data:text/html," + quote(html)


def marker(color):
    # An odd length flips the background. A different value per desktop
    # exposes a misdirected paste even when both backgrounds flip.
    return "é" + color


def first_code(mode, color, output, *, events="", competing=False):
    if mode == "idle":
        return "log(windows())"
    if mode == "native":
        code = [f"w = launch('/usr/bin/python3', {PROBE!r}, {str(output)!r}, {color!r})\nassert '[focused]' in w"]
    else:
        focus = "" if competing else "p.bring_to_front()\n"
        code = ["p = browser()", f"p.goto({web(color) + events!r})", focus + "p.locator('input').focus()"]
    code.extend([f"paste_text({marker(color)!r})", wait_for_color(color, True)])
    if events:
        # In the concurrent startup probe only, record local timestamps.
        # The caller reads them in the same follow-up as the trusted events.
        return "stamps = [time.monotonic()]\n" + "\nstamps.append(time.monotonic())\n".join(code)
    return "\n".join(code)


async def first(lab, stack, thread, mode, cap, color, output):
    start = time.monotonic()
    if mode == "bare":
        await asyncio.to_thread(lab.command, thread, "start", AGENT_DESKTOP_MAX=str(cap))
        ready = elapsed(start)
        path = lab.command(thread, "shot").split()[0]
        with Image.open(path) as screen:
            require(screen.size == (1280, 800) and screen.convert("L").getextrema()[0] != screen.convert("L").getextrema()[1],
                    "no desktop")
        return None, dict(start_ms=ready, cold_ms=elapsed(start))
    session = await stack.enter_async_context(lab.connect(thread, AGENT_DESKTOP_MAX=str(cap)))
    connected = elapsed(start)
    answer = await lab.ask(session, first_code(mode, color, output))
    require(answer == ("No app windows." if mode == "idle" else "ack"), "first result")
    return session, dict(connect_ms=connected, cold_ms=elapsed(start))


async def action(lab, session, code, expected):
    start = time.monotonic()
    reply = await lab.ask(session, code)
    require(reply == expected, "trace mismatch")
    return elapsed(start)


async def trace(lab, mode, sessions, outputs):
    timings = {}
    for index, char in enumerate(TRACE):
        tasks = []
        counters = meter.contention()
        for session, color in zip(sessions, COLORS):
            if mode == "idle":
                code, expected = "log(windows())", "No app windows."
            else:
                code = f"pyautogui.press({char!r})" + wait_for_color(color, index % 2)
                expected = "ack"
            tasks.append(action(lab, session, code, expected))
        timings.setdefault("warm_ms", []).extend(await asyncio.gather(*tasks))
        for key, value in meter.difference(meter.contention(), counters).items():
            timings.setdefault("warm_" + key, []).append(value)
    for session, output, color in zip(sessions, outputs, COLORS):
        if mode == "native":
            require(output.read_text() == marker(color) + TRACE, "native trace")
        if mode == "chrome":
            require(await lab.ask(session, "log(p.locator('input').input_value())") == marker(color) + TRACE, "browser trace")
        for key, code in [("windows", "log(windows())"), ("ui", "log(ui())")] if mode != "idle" else []:
            start = time.monotonic()
            reply = await lab.ask(session, code)
            timings.setdefault(key + "_ms", []).append(elapsed(start))
            require(reply and "timed out" not in reply and "unavailable" not in reply, "text read")
            if key == "ui" and mode == "native":
                require("text" in reply and marker(color) + TRACE in reply, "wrong accessibility value")
        start = time.monotonic()
        _, frame = await lab.ask(session, "view(0)", image=True)
        timings.setdefault("view_ms", []).append(elapsed(start))
        if mode != "idle":
            require(frame.getpixel((640, 450))[:3] == tuple(c ^ 255 for c in rgb(color)), "final color")
    return timings


async def idle(lab, threads, groups):
    await asyncio.sleep(SETTLE)
    before = meter.snapshot(threads, groups)
    start = time.monotonic()
    cpu = meter.cpu()
    await asyncio.sleep(IDLE)
    end = meter.cpu()
    duration = time.monotonic() - start
    after = meter.snapshot(threads, groups)
    after["pre_idle_peak_bytes"] = before["slice_peak_bytes"]
    # All direct processes started during this sample. Track their live thread
    # costs and completed helpers separately from user.slice, including settling.
    after["direct_pre_idle_cpu_s"] = meter.interval(
        meter.Snapshot(host=before["host"]), before, 0, 0)["direct_cpu_s"]
    return after, meter.interval(before, after, end - cpu, duration)


async def queued(lab, retiring, retiring_client):
    thread = lab.new("queued")
    env = dict(os.environ, AGENT_DESKTOP_ID=thread, AGENT_DESKTOP_MAX="2", AGENT_DESKTOP_EVICT_SECONDS="0")
    start = time.monotonic()
    proc = await asyncio.create_subprocess_exec(lab.cli, "start", "--wait", "30", env=env,
                                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        async with asyncio.timeout(45):
            require(b"Waiting for a desktop slot" in await proc.stderr.readline(), "request was not queued")
            # Both fronts held their shared locks at admission, even with a zero eviction grace.
            disconnect = time.monotonic()
            await retiring_client.aclose()
            begin = time.monotonic()
            await asyncio.to_thread(lab.command, retiring, "stop")
            free = time.monotonic()
            await proc.communicate()
        result = dict(queue_ms=elapsed(start), free_to_ready_ms=elapsed(free), first_stop_ms=(free-begin)*1000)
        result["retiring_disconnect_ms"] = (begin-disconnect)*1000
        require(proc.returncode == 0 and is_active(thread), "no queued desktop")
        verify_desktop(lab.release, thread, worker=False)
        since = properties(unit(thread), "InactiveExitTimestampMonotonic")["InactiveExitTimestampMonotonic"]
        result["before_activation_ms"] = int(since)/1000 - start*1000
        lab.stop(thread)
        lab.stopped(retiring)
        return result
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()


async def sample(lab, threads, mode, returning, row):
    outputs = [HOME / (t + ".txt") for t in threads]
    count = len(threads)
    row.update(count=count, mode=mode, returning=returning, disk_before=meter.disk(threads),
               host_before=meter.memory(), phase="start", starts=[])
    lab.event(mode, count=count, returning=int(returning))
    row["slice_before"] = meter.slice_memory()
    meter.counters()  # sample boundary, reset this observer's slice peak
    started = time.monotonic()
    initial_cpu = meter.cpu()
    async with AsyncExitStack() as stack:
        sessions = []
        for t, color, path in zip(threads, COLORS, outputs):
            client = await stack.enter_async_context(AsyncExitStack())
            counters = meter.contention()
            session, timings = await first(lab, client, t, mode, count, color, path)
            timings.update({f"start_{k}": v for k, v in meter.difference(meter.contention(), counters).items()})
            row["starts"].append(timings)
            sessions.append(session)
        row.update(start_cpu_s=meter.cpu()-initial_cpu, startup_wall_ms=elapsed(started), phase="identity")
        groups = []
        for t, timings in zip(threads, row["starts"]):
            verify_desktop(lab.release, t, chrome=mode == "chrome", worker=mode != "bare")
            groups.append(lab.observe(t))
            stamps = properties(unit(t), "ActiveEnterTimestampMonotonic", "InactiveExitTimestampMonotonic")
            timings["activation_ms"] = (int(stamps["ActiveEnterTimestampMonotonic"]) -
                                        int(stamps["InactiveExitTimestampMonotonic"])) / 1000
        row["phase"] = "settle"
        snap, row["idle"] = await idle(lab, threads, groups)
        row["settled"] = snap
        counts = snap["processes"]
        require(counts.get("front", 0) == counts.get("worker", 0) == (0 if mode == "bare" else count), "MCP count")
        require(counts["Xtigervnc"] == count and (mode != "chrome" or counts["chrome"] >= count*2), "tree count")
        lab.event("settled", pss_kib=sum(snap["pss_kib"].values()), cpu_s=round(row["idle"]["cpu_s"], 6),
                  processes=sum(counts.values()))
        if mode != "bare":
            row["phase"] = "trace"
            start = time.monotonic()
            before_cpu = meter.cpu()
            row["timings"] = await trace(lab, mode, sessions, outputs)
            trace_cpu = meter.cpu()-before_cpu
            seconds = time.monotonic()-start
            post = meter.snapshot(threads, groups)
            row["post"] = post
            row["trace"] = meter.interval(snap, post, trace_cpu, seconds)
        if mode == "chrome" and row["plan"] == "study":
            from study import forms
            row["forms"] = await forms(lab, sessions[0], threads, groups, post)
        if mode == "native" and count == 1:
            row["phase"] = "handoff"
            start = time.monotonic()
            lab.command(threads[0], "handoff", "synthetic")
            row["handoff_ms"] = elapsed(start)
            lab.command(threads[0], "handoff-active")
            row["handoff"], row["handoff_idle"] = await idle(lab, threads, groups)
            require(row["handoff"]["processes"]["handoff"] >= 1, "missing listener")
            start = time.monotonic()
            lab.command(threads[0], "release")
            require("[focused]" in await lab.ask(sessions[0], "log(windows())"), "failed to release")
            row["release_ms"] = elapsed(start)
        row.update(phase="teardown", service=[meter.service(g) for g in groups],
                   disk_running=meter.disk(threads))
        for service in row["service"]:
            require(service["events"]["oom_kill"] == 0, "OOM")
        pending = threads.copy()
        times = []
        teardown_cpu = meter.cpu()
        if mode == "native" and count == 2:
            row["phase"] = "queue"
            row["queue"] = await queued(lab, pending.pop(), client)
            times.append(row["queue"]["first_stop_ms"])
            require(outputs[0].stem in await lab.ask(sessions[0], "log(windows())")
                    and outputs[0].read_text() == marker(COLORS[0]) + TRACE, "evicted or changed active work")
            row["phase"] = "teardown"
        closed = time.monotonic()
    row["disconnect_ms"] = elapsed(closed) + row.get("queue", {}).get("retiring_disconnect_ms", 0)
    for t in pending:
        start = time.monotonic()
        lab.command(t, "stop")
        times.append(elapsed(start))
        lab.stopped(t)
    row.update(stop_ms=times, teardown_cpu_s=meter.cpu()-teardown_cpu, disk_after=meter.disk(threads),
               slice_after=meter.slice_memory(),
               teardown_peak_bytes=meter.counters()["slice_peak_bytes"], host_after=meter.memory(), phase="done")
    lab.event("sample-ok", cold_ms=round(row["starts"][0]["cold_ms"]), stop_ms=round(times[-1]))


def environment():
    packages = subprocess.check_output([
        "dpkg-query", "-W", "tigervnc-standalone-server", "xfce4-session", "xfwm4", "google-chrome-stable",
        "libreoffice-calc", "python3", "systemd", "libgtk-3-0t64",
    ], text=True)
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    quota, period = (meter.SLICE / "cpu.max").read_text().split()
    require(int(quota) == 2 * int(period), "unconstrained slice")
    return dict(cpu=cpu, cores=sorted(os.sched_getaffinity(0)), quota=int(quota), period=int(period),
                kernel=platform.release(), versions=dict(line.split() for line in packages.splitlines()),
                host_kib=meter.fields(Path("/proc/meminfo"))["MemTotal:"])


async def test(lab):
    revision, arm, repeat, plan = sys.argv[2:6]
    require(len(os.sched_getaffinity(0)) == 2, "expected two CPUs")
    runner = environment()
    async def record(threads, mode, returning, trial=None):
        sample_start = time.monotonic()
        row = dict(revision=revision, arm=arm, repeat=int(repeat), settle_s=SETTLE, idle_s=IDLE,
                   hz=meter.TICKS, cores=runner["cores"], runner=runner, plan=plan, success=False)
        if trial:
            row["trial"] = trial
        try:
            await sample(lab, threads, mode, returning, row)
            row["success"] = True
        except BaseException as exc:
            from lab import leaves
            row.update(failures=[type(f).__name__ for f in leaves(exc)], failed_at_ms=elapsed(lab.start),
                       sample_ms=elapsed(sample_start), trace_tail=list(lab.trace)[-20:])
            raise
        finally:
            with (RESULTS / "metrics.jsonl").open("a") as log:
                print(json.dumps(row, separators=(",", ":")), file=log)

    if plan == "study":
        from study import setting, trials
        for name, mode in trials(arm, int(repeat)):
            with setting(name):
                await record([lab.new("perf")], mode, False, name)
        return

    for n in [1, 2, 4] if plan == "compare" else [1]:
        for mode in ("bare", "idle", "native", "chrome"):
            threads = [lab.new("perf") for _ in range(n)]
            for returning in ([False, True] if mode != "bare" or plan == "compare" else [False]):
                await record(threads, mode, returning)


if __name__ == "__main__":
    run_lab(test, "bench")

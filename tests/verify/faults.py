"""Interleave real commands on disposable services. Signal only a validated member via its pidfd."""
import asyncio
from contextlib import contextmanager
import os
from pathlib import Path
import signal
import socket
import subprocess

from isolation import COLORS, PROBE, open_probe
from lab import HOME, group_of, is_active, require, run_lab, runtime, until
from runtime import DATA, argv, pids, properties, token, unit


def member(group, command):
    for pid in pids(group):
        try:
            if command in argv(pid):
                return pid
        except (FileNotFoundError, ProcessLookupError):
            continue


def state(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except FileNotFoundError:
        return None


@contextmanager
def paused(pid, group, command):
    fd = os.pidfd_open(pid)
    try:
        require(pid in pids(group) and command in argv(pid), "unexpected process")
        signal.pidfd_send_signal(fd, signal.SIGSTOP)
        try:
            yield
        finally:
            signal.pidfd_send_signal(fd, signal.SIGCONT)
    finally:
        os.close(fd)


async def focus(lab):
    t = lab.new("focus")
    a, b = HOME / f"{t}-a.txt", HOME / f"{t}-b.txt"
    async with lab.connect(t) as session:
        await open_probe(lab, session, a, COLORS[0])
        owner = int(await lab.ask(session, """owner = subprocess.Popen(['xclip','-quiet','-selection','clipboard'],
    stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
owner.stdin.write(b'synthetic')
owner.stdin.close()
time.sleep(.1)
assert subprocess.check_output(['xclip','-o','-selection','clipboard']) == b'synthetic'
log(owner.pid)"""))
        group = lab.observe(t)
        with paused(owner, group, "xclip"):
            await until(lambda: state(owner) == "T")
            pending = asyncio.create_task(session.call_tool("python", {"code": "paste_text('only-for-first')"}))
            await until(lambda: member(group, str(lab.release / "lib/text.py")))
            # Stall the previous clipboard while a different app becomes the foreground target.
            await asyncio.sleep(.25)
            require(not pending.done(), "paste did not wait for clipboard")
            lab.command(t, "open", "--wait", "/usr/bin/python3", PROBE, str(b), COLORS[1])
        reply = await asyncio.wait_for(pending, 15)
        require(b.stem in (await lab.ask(session, "log(windows())")).splitlines()[0], "focus did not change")
        lab.event("paste-interrupted", first=int(bool(a.read_text())), other=int(bool(b.read_text())),
                  rejected=int(bool(reply.isError)))
        require(reply.isError and not a.read_text() and not b.read_text(), "misdirected paste")
        await lab.ask(session, "paste_text('retry')")
        await until(lambda: b.read_text() == "retry")
        await lab.ask(session, "assert subprocess.check_output(['xclip','-o','-selection','clipboard']) == b'synthetic'")
    lab.stop(t)


async def recording(lab):
    t = lab.new("record")
    lab.command(t, "start")
    group = lab.observe(t)
    path = Path(lab.command(t, "record", "start"))
    pid = member(group, "ffmpeg")
    fd = os.pidfd_open(pid)
    try:
        require(str(path) in argv(pid) and pid in pids(group), "wrong recorder")
        signal.pidfd_send_signal(fd, signal.SIGKILL)
    finally:
        os.close(fd)
    await until(lambda: state(pid) in ("Z", None))
    await asyncio.sleep(1)
    lab.event("retained-recorder", zombie=int(state(pid) == "Z"))
    require(state(pid) is None, "dead recorder retained between requests")
    second = lab.command(t, "record", "start")
    require(second != str(path) and lab.command(t, "record", "start") == second, "duplicate recorder")
    require(lab.command(t, "record", "stop") == second, "record stop mismatch")
    result = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", second, "-f", "null", "-"],
                            capture_output=True, timeout=8)
    lab.event("interrupted-video", invalid_left=int(path.exists()), decoded=int(result.returncode == 0))
    require(not path.exists() and not result.returncode, "corrupt video retained")
    lab.stop(t)


async def seeding(lab):
    login = lab.new(login=True)
    t = lab.new("copy")
    lab.command(login, "start")
    parent = lab.observe(login).parent
    lab.stop(login)
    source = DATA / token(login) / "chrome/Default"
    pad = source / "Synthetic"
    pad.mkdir()
    for i in range(1024):
        (pad / str(i)).write_text("test")
    old = (source / "Preferences").stat()
    start = asyncio.create_task(asyncio.to_thread(lab.command, t, "start"))
    group = parent / unit(t)
    script = str(lab.release / "lib/chrome-seed.py")
    pid = await until(lambda: member(group, script))
    with paused(pid, group, script):
        await until(lambda: state(pid) == "T")
        reopen = asyncio.create_task(asyncio.to_thread(lab.command, login, "start"))
        await until(lambda: properties(unit(login), "ActiveState")["ActiveState"] in ("activating", "active"))
        await asyncio.wait([reopen], timeout=4)
        changed = not os.path.samestat(old, (source / "Preferences").stat())
        crossed = is_active(login) or changed
    await asyncio.gather(start, reopen)
    lab.event("login-race", overlapping=int(crossed))
    require(not crossed, "login changed during copy")
    require((DATA / token(t) / "chrome/Default/Synthetic/1023").read_text() == "test", "incomplete seed")
    lab.stop(t)
    lab.stop(login)


async def stale(lab):
    t = lab.new("stale")
    lab.command(t, "start")
    root = runtime(t)
    previous = (root / "lease").stat()
    display = (root / "display").read_text().splitlines()[0]
    lab.stop(t)
    # Simulate a server crash at our own last display. Never overwrite an existing lock/socket.
    number = display[1:]
    lock = Path(f"/tmp/.X{number}-lock")
    peer = f"/tmp/.X11-unix/X{number}"
    with subprocess.Popen(["true"]) as dead:
        dead.wait()
    with lock.open("x") as file, socket.socket(socket.AF_UNIX) as orphan:
        file.write(f"{dead.pid:10d}\n")
        file.flush()
        orphan.bind(peer)
        desc = lab.command(t, "start")
        require(desc.startswith(f"DISPLAY={display} "), "stale reservation")
        require(not os.path.samestat(os.fstat(file.fileno()), lock.stat()), "stale X lock survived")
    lab.command(t, "_guard", status=4, AGENT_DESKTOP_EXPECTED_LEASE=f"{previous.st_dev}:{previous.st_ino}",
                AGENT_DESKTOP_EXPECTED_DISPLAY=display)
    lab.stop(t)


async def test(lab):
    failures = []
    for scenario in (focus, recording, seeding, stale):
        lab.event(scenario.__name__)
        try:
            await scenario(lab)
        except Exception as exc:
            failures.append(exc)
            lab.event(scenario.__name__ + "-failed")
            lab.cleanup()
        else:
            lab.event(scenario.__name__ + "-ok")
    if failures:
        raise ExceptionGroup("fault checks", failures)


if __name__ == "__main__":
    run_lab(test, "faults")

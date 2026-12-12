"""Installed tests only. Helpers for a disposable VM with a real user manager."""
import asyncio
from collections import deque
from contextlib import asynccontextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time
import traceback
from uuid import uuid4

from runtime import DATA, HOME, RUN, STATE, argv, cgroup, ctl, matches, properties, token, unit, worker_pid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import client, png

RESULTS = HOME / "results"
LOGIN = "owndesk-login"


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def elapsed(t):
    return round((time.monotonic() - t) * 1000, 3)


async def until(predicate, timeout=10):
    deadline = time.monotonic() + timeout
    while not (value := predicate()):
        if time.monotonic() >= deadline:
            raise TimeoutError("state deadline")
        await asyncio.sleep(.05)
    return value


def group_of(thread):
    return cgroup(properties(unit(thread), "ControlGroup")["ControlGroup"])


def is_active(thread):
    return properties(unit(thread), "ActiveState")["ActiveState"] == "active"


def runtime(thread):
    return RUN / f"agent-desktop-{token(thread)}"


def no_locks(thread):
    for name in ("input", "batch", "client"):
        path = STATE / token(thread) / (name + ".lock")
        if path.exists():
            with path.open("rb") as fd:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


class Lab:
    def __init__(self, release):
        require(__debug__ and os.getuid() != 0 and HOME == Path("/home/odverify")
                and Path("/etc/os-release").read_text().find('VERSION_ID="24.04"') != -1
                and (HOME / ".config/systemd/user/verify.service").is_file(), "disposable Ubuntu user required")
        self.release = Path(release).resolve(strict=True)
        current = HOME / ".local/lib/owndesk/current"
        require(self.release == current.resolve() and (self.release / ".complete").is_file()
                and Path(sys.executable).parent.samefile(self.release / "mcp/.venv/bin"), "wrong release")
        self.cli = self.release / "bin/agent-desktop"
        self.server = self.release / "mcp/server.py"
        self.trace = deque(maxlen=100)
        self.made = []
        self.groups = {}
        self.calls = 0
        self.shots = 0
        self.start = time.monotonic()
        RESULTS.mkdir(mode=0o700, exist_ok=True)
        require(not ctl("list-units", "--no-legend", "agent-desktop@*.service"), "busy VM")

    def new(self, kind="check", *, login=False):
        thread = LOGIN if login else f"odv-{kind}-{uuid4().hex[:12]}"
        require(not any((p / token(thread)).exists() for p in (DATA, STATE)), "profile already exists")
        self.made.append(thread)
        return thread

    def event(self, label, **values):
        require(re.fullmatch("[a-z0-9._-]{1,50}", label) and
                all(type(v) in (int, float, bool) for v in values.values()), "unsafe trace")
        self.trace.append(dict(event=label, ms=elapsed(self.start), **values))
        if not label.startswith("cli.") and label not in ("connect", "python"):
            print("SAFE", label, *(f"{k}={v}" for k, v in self.trace[-1].items() if k != "event"), flush=True)

    def command(self, thread, *args, status=0, timeout=90, **extra):
        require(thread in self.made, "unknown desktop")
        self.event("cli." + args[0].lstrip("_"), thread=self.made.index(thread))
        env = dict(os.environ, AGENT_DESKTOP_ID=thread, **extra)
        proc = subprocess.run([self.cli, *args], env=env, capture_output=True, text=True, timeout=timeout)
        if proc.returncode != status:
            tags = dict(start="Could not start the desktop", view="private display", busy="desktop slots",
                        timeout="Timed out", takeover="Human takeover", stop="Could not stop",
                        service="systemd", lock="Could not lock", collision="token collision")
            self.event("cli-error", verb_start=int(args[0] == "start"), code=abs(proc.returncode),
                       signal=int(proc.returncode < 0), **{k: int(v in proc.stderr) for k, v in tags.items()})
        require(proc.returncode == status, f"CLI {args[0]} status {proc.returncode}, expected {status}")
        return proc.stdout.strip()

    @asynccontextmanager
    async def connect(self, thread, **extra):
        require(thread in self.made, "unknown desktop")
        self.event("connect", thread=self.made.index(thread))
        async with client(self.server, thread, **extra) as session:
            require([t.name for t in (await session.list_tools()).tools] == ["python"], "MCP discovery")
            yield session

    async def ask(self, session, code, *, error=False, image=False):
        self.calls += 1
        self.event("python", call=self.calls)
        async with asyncio.timeout(112):
            reply = await session.call_tool("python", {"code": code})
        if reply.isError and not error:
            # Classify only predeclared symptoms. Never print a reply, URL or input.
            reason = " ".join(b.text for b in reply.content if b.type == "text").casefold()
            tags = dict(timeout="timeout", paste="paste", focus="focused window",
                        clipboard="clipboard", endpoint="endpoint", mismatch="assertionerror",
                        disconnected="connection closed", worker="worker exited", color="acknowledged input",
                        display="desktop display", policy="takeover", chrome="chrome")
            self.event("mcp-error", **{k: int(v in reason) for k, v in tags.items()})
            for stage in re.findall(r"(?m)^catalog-step ([1-3])$", reason):
                self.event("catalog-step", stage=int(stage))
            if match := re.search(r"(?m)^browser-step ([0-4]) ([01]) (-?1|0) (-?1|0) (-?1|0)$", reason):
                stage, window, page, field, entered = map(int, match.groups())
                self.event("browser-step", stage=stage, window=window, valid=int(page >= 0),
                           page=int(page == 1), field=int(field == 1), entered=int(entered == 1))
        require(bool(reply.isError) == error, "MCP result")
        kinds = [b.type for b in reply.content]
        require(kinds.count("image") == int(image) and not set(kinds) - {"text", "image"}, "unexpected output")
        text = "".join(b.text for b in reply.content if b.type == "text").strip()
        if image:
            self.shots += 1
            return text, png(next(b for b in reply.content if b.type == "image"))
        return text

    def observe(self, thread):
        group = group_of(thread)
        display = (runtime(thread) / "display").read_text().splitlines()[0]
        self.groups[thread] = group, display
        return group

    async def interrupt(self, thread):
        # A readable pidfd proves exit, independently of when the parent reaps.
        pid = worker_pid(self.observe(thread), self.release)
        fd = os.pidfd_open(pid)
        try:
            require(matches(argv(pid), self.release / "mcp/worker.py"), "worker ownership")
            signal.pidfd_send_signal(fd, signal.SIGKILL)
            await until(lambda: select.select([fd], [], [], 0)[0])
        finally:
            os.close(fd)
        return pid

    def stopped(self, thread):
        fields = properties(unit(thread), "ActiveState", "Result", "ExecStop", "ExecStopPost")
        if fields["ActiveState"] == "failed":
            for key in ("ExecStop", "ExecStopPost"):
                for status in re.findall(r"status=(\d+)", fields.get(key, "")):
                    self.event(key.lower(), thread=self.made.index(thread), status=int(status))
            self.event("unit-failed", thread=self.made.index(thread))
        require(not runtime(thread).exists() and fields["ActiveState"] == "inactive", "desktop not stopped")
        if thread in self.groups:
            group, display = self.groups.pop(thread)
            require(not group.exists(), "cgroup leak")
            proc = subprocess.run(["python3", self.release / "lib/stop-clean.py", token(thread),
                                   "--check", "--display", display], capture_output=True, timeout=6)
            require(proc.returncode == 0 and not proc.stderr, "process leak")
            n = display[1:]
            lock, sock = (os.path.lexists(p) for p in (f"/tmp/.X{n}-lock", f"/tmp/.X11-unix/X{n}"))
            probe=STATE / token(thread) / "probe"
            if probe.exists():
                path=Path(f"/tmp/.X{n}-lock")
                self.event("browser", probe=int(probe.read_text()),lock=int(lock),socket=int(sock),
                          proc=int(lock and Path(f"/proc/{int(path.read_text())}").exists()))
            if lock or sock:
                self.event("display-leak", lock=int(lock), socket=int(sock))
                raise AssertionError("display leak")
        no_locks(thread)

    def stop(self, thread):
        if is_active(thread):
            self.observe(thread)
        self.command(thread, "stop")
        self.stopped(thread)

    def cleanup(self):
        for thread in self.made:
            if is_active(thread):
                self.command(thread, "release")
                self.stop(thread)
        require(not ctl("list-units", "--no-legend", "agent-desktop@*.service",
                        "agent-desktop-handoff@*.service"), "service leak")
        for thread in self.made:
            self.stopped(thread)

    def save(self, name):
        (RESULTS / f"{name}.json").write_text(json.dumps(list(self.trace)) + "\n")


def run_lab(test, name):
    lab = Lab(sys.argv[1])
    try:
        asyncio.run(test(lab))
    except BaseException as exc:
        lab.event("failure")
        # Exception messages may contain code, URLs or page contents.
        for inner in leaves(exc):
            for frame in traceback.extract_tb(inner.__traceback__):
                if Path(frame.filename).parent == Path(__file__).parent:
                    print(f'File "{Path(frame.filename).name}", line {frame.lineno}, in {frame.name}')
            print(type(inner).__name__ + ":")
        raise SystemExit(1) from None
    finally:
        lab.save(name)
        lab.cleanup()
    print(f"PASS {name} calls={lab.calls} images={lab.shots}", flush=True)


def leaves(exc):
    if isinstance(exc, BaseExceptionGroup):
        for sub in exc.exceptions:
            yield from leaves(sub)
    else:
        yield exc

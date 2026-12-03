"""MCP front for the python tool.

It never runs agent code and never joins a desktop cgroup, so it outlives
desktop restarts. Each batch runs in a disposable worker (worker.py) that
lives in the desktop's cgroup and process group.
"""
import asyncio
import fcntl
import json
import math
import os
import select
import signal
import subprocess
import sys
import threading
import time
from hashlib import sha256
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import CallToolResult, ImageContent, TextContent, Tool

server = Server("pyautogui")
SERVER_DIR = Path(__file__).resolve().parent
DESKTOP_CLI = SERVER_DIR.parent / "bin/agent-desktop"
RESTARTED = "The desktop was restarted. Open apps and Python variables were reset."
thread_id = os.environ.get("T3CODE_THREAD_ID")
worker = None
worker_lease = None
worker_env = None
client_lock = None
closing = False
calls = threading.Lock()
active = None  # The cancellation flag of the call that owns the worker.
unreported_reset = False  # A cancelled call lost its variables without being told.


def call_seconds():
    try:
        seconds = float(os.environ.get("OWNDESK_CALL_SECONDS", 100))
    except ValueError:
        return 100.0
    return seconds if math.isfinite(seconds) and seconds > 0 else 100.0


@server.list_tools()
async def list_tools():
    return [Tool(
        name="python",
        description=(
            "Run Python on this thread's private desktop. Variables persist for this connection. "
            "Use browser() for a Playwright Page in private Chrome, or log(windows()) and log(ui()) "
            "to read a native window. view() attaches a screenshot. Use pyautogui for input, "
            "paste_text(text) for UTF-8, and log(launch(*argv, wait=15)) for the new window. "
            "Use wait=0 for commands without a window. screenshot() returns "
            "a PIL image and display(img) attaches it. Finish GUI actions in this call. "
            "Use the shell CLI for recording, takeover or stop.\n"
            "Read pyautogui.pixel(x, y) or screenshot().getpixel((x, y)) to check a state like "
            "an LED blink without returning an image."
        ),
        inputSchema={
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
            "additionalProperties": False,
        },
    )]


def state_dir(create=True):
    if not thread_id or not thread_id.strip() or any(
        ord(char) < 32 or ord(char) == 127 or char == "$" for char in thread_id
    ) or thread_id == "%T3CODE_THREAD_ID%" or os.environ.get("T3CODE_THREAD_ID") != thread_id:
        raise RuntimeError("A resolved, unchanged T3CODE_THREAD_ID is required.")
    if os.environ.get("AGENT_DESKTOP_ID", thread_id) != thread_id:
        raise RuntimeError("AGENT_DESKTOP_ID does not match T3CODE_THREAD_ID.")
    token = sha256(os.fsencode(thread_id)).hexdigest()[:12]
    state = Path.home() / ".local/state/agent-desktop" / token
    if create:
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
    return state


def open_lock(name):
    return os.fdopen(os.open(state_dir() / name, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600), "rb")


def batch_lock():
    return open_lock("batch.lock")


def hold_client_lock():
    # Other components test this lock to see whether an agent session is connected.
    global client_lock
    if client_lock is None:
        lock = open_lock("client.lock")
        fcntl.flock(lock, fcntl.LOCK_SH)
        client_lock = lock


def hold_known_client_lock():
    # A thread that has used a desktop before counts as connected from the start,
    # so its parked desktop is not taken before this session's first call.
    try:
        if state_dir(create=False).is_dir():
            hold_client_lock()
    except (OSError, RuntimeError):
        pass


def checked(result):
    if result.returncode:
        raise RuntimeError(os.fsdecode(result.stderr).strip() or "Could not attach the private desktop.")


def check_open(cancelled):
    if closing:
        raise RuntimeError("The MCP session is closing.")
    if cancelled.is_set():
        raise RuntimeError("The call was cancelled.")


def spawn_worker(deadline, cancelled):
    """Attach the desktop, starting it if needed, and start a worker on it."""
    global worker, worker_lease, worker_env
    check_open(cancelled)
    env = dict(os.environ)
    env.pop("AGENT_DESKTOP_ID", None)
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise subprocess.TimeoutExpired("_env", 0)
    result = subprocess.run([DESKTOP_CLI, "_env"], env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=min(55, remaining))
    checked(result)
    values = dict(item.split(b"=", 1) for item in result.stdout.split(b"\0") if item)
    hold_client_lock()
    # The client may have disconnected or cancelled while the desktop was starting.
    check_open(cancelled)
    # Use the allocator's environment, including removals of inherited GUI settings.
    for name in (b"_", b"SHLVL", b"PWD", b"OLDPWD"):
        values.pop(name, None)
    worker_env = values
    worker = subprocess.Popen(
        [sys.executable, "-Bu", SERVER_DIR / "worker.py"], env=values,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, start_new_session=True,
    )
    os.set_blocking(worker.stdin.fileno(), False)
    previous, worker_lease = worker_lease, values[b"AGENT_DESKTOP_LEASE_ID"]
    return previous is not None and previous != worker_lease


def worker_exited(process):
    # Look without reaping, so the worker's PID and group stay reserved.
    try:
        return os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
    except ChildProcessError:
        return True


def kill_worker_group(process):
    # The worker leads its own process group, which also holds the
    # Playwright driver and anything agent code started. Once the worker
    # has been reaped its group ID may belong to another process.
    if process.returncode is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        process.wait()


def stop_worker():
    global worker
    if worker is not None:
        kill_worker_group(worker)
        worker.stdin.close()
        worker.stdout.close()
        worker = None


def release_input():
    # A batch stopped midway can leave a key or mouse button held down on the desktop.
    try:
        subprocess.run([sys.executable, "-B", SERVER_DIR / "worker.py", "release"], env=worker_env,
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def exchange(code, deadline):
    """Send one batch. Return (started, reply); reply is None if the worker exited."""
    request = memoryview(json.dumps({"code": code}).encode() + b"\n")
    send = worker.stdin.fileno()
    while request:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([], [send], [], remaining)[1]:
            raise TimeoutError
        try:
            request = request[os.write(send, request):]
        except BlockingIOError:
            continue
        except BrokenPipeError:
            return False, None
    fd = worker.stdout.fileno()
    buffer = b""
    started = False
    while True:
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            message = json.loads(line)
            if message.get("started"):
                started = True
            else:
                return started, message
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        if not select.select([fd], [], [], min(remaining, 0.5))[0]:
            # A child of the worker can hold the pipe open after the worker exits.
            if worker_exited(worker):
                return started, None
            continue
        chunk = os.read(fd, 1 << 20)
        if not chunk:
            return started, None
        buffer += chunk


def error(text):
    return CallToolResult(content=[TextContent(type="text", text=text)], isError=True)


def run_call(code, seconds, deadline, cancelled):
    global unreported_reset
    notice = None
    for _ in range(2):
        if worker is not None and worker_exited(worker):
            stop_worker()
            notice = "lost"
        if worker is None:
            try:
                restarted = spawn_worker(deadline, cancelled)
            except subprocess.TimeoutExpired:
                return error(f"The desktop did not start within {seconds:g} s. Retry the call.")
            if restarted:
                notice = RESTARTED
            elif notice == "lost" or unreported_reset:
                notice = "The Python worker stopped. Python variables were reset."
            unreported_reset = False
        try:
            check_open(cancelled)
            started, reply = exchange(code, deadline)
        except TimeoutError:
            stop_worker()
            release_input()
            return error(f"The call ran longer than {seconds:g} s and was stopped. Python variables "
                         "were reset. The desktop and its apps are still running. "
                         "Split long waits across calls.")
        if reply is not None and not reply.get("stale"):
            break
        stop_worker()
        if started:
            release_input()
            return error("The Python worker exited during the call. Python variables were reset. "
                         "Check windows() before retrying.")
        # The desktop stopped or restarted before the code ran. Attach once more.
        notice = "lost"
    else:
        return error("The private desktop changed again while attaching. Retry the call.")

    text = reply["text"]
    if notice and notice != "lost":
        text = f"{notice}\n{text}"
    content = [TextContent(type="text", text=text)] if text else []
    content.extend(ImageContent(type="image", mimeType="image/png", data=data) for data in reply["images"])
    return CallToolResult(content=content, isError=reply["error"])


def run_batch(arguments, seconds, deadline, cancelled):
    global active
    with calls:
        active = cancelled
        try:
            check_open(cancelled)
            if time.monotonic() >= deadline:
                return error("An earlier call was still running, so this one did not start. Retry the call.")
            with batch_lock() as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise RuntimeError("The desktop is busy. Retry after the current batch or takeover.") from None
                return run_call(arguments["code"], seconds, deadline, cancelled)
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as failure:
            return error(str(failure))
        finally:
            active = None


@server.call_tool()
async def call_tool(name, arguments):
    global unreported_reset
    if name != "python":
        raise ValueError(f"Unknown tool: {name}")
    # One deadline, from receipt, covers queueing, starting the desktop and the code.
    seconds = call_seconds()
    cancelled = threading.Event()
    try:
        return await asyncio.to_thread(run_batch, arguments, seconds, time.monotonic() + seconds, cancelled)
    except asyncio.CancelledError:
        # The client gave up on this call. Stop its code; a queued call never starts.
        cancelled.set()
        process = worker
        if active is cancelled and process is not None:
            kill_worker_group(process)
            unreported_reset = True
        raise


def terminate(signum, _frame):
    # Take the worker and the agent code it is running down with the front.
    process = worker
    if process is not None and process.returncode is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    os._exit(128 + signum)


async def main():
    global closing
    try:
        async with stdio_server() as (incoming, outgoing):
            await server.run(incoming, outgoing, server.create_initialization_options())
    finally:
        closing = True
        process = worker
        if process is not None:
            # A running call sees the worker exit and releases its thread.
            kill_worker_group(process)
            if calls.acquire(blocking=False):
                stop_worker()
                calls.release()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, terminate)
    hold_known_client_lock()
    asyncio.run(main())
    # asyncio has joined the call thread by now, so nothing can start another worker.
    stop_worker()

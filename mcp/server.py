"""MCP front for the python tool.

It never runs agent code and never joins a desktop cgroup, so it outlives
desktop restarts. Each batch runs in a disposable worker (worker.py) that
lives in the desktop's cgroup and process group.
"""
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
from functools import cache
from hashlib import sha256
from pathlib import Path
from queue import SimpleQueue

SERVER_DIR = Path(__file__).resolve().parent
DESKTOP_CLI = SERVER_DIR.parent / "bin/agent-desktop"
LARGE_REPLY = 1 << 20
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


VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
TOOL = dict(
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
)


def state_dir(create=True):
    if not thread_id or not thread_id.strip() or any(
        ord(char) < 32 or ord(char) == 127 or char == "$" for char in thread_id
    ) or thread_id == "%T3CODE_THREAD_ID%":
        raise RuntimeError("A resolved T3CODE_THREAD_ID is required.")
    if os.environ.get("AGENT_DESKTOP_ID", thread_id) != thread_id:
        raise RuntimeError("AGENT_DESKTOP_ID does not match T3CODE_THREAD_ID.")
    token = sha256(os.fsencode(thread_id)).hexdigest()[:12]
    state = Path.home() / ".local/state/agent-desktop" / token
    if create:
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
    return state


def open_lock(name):
    return os.fdopen(os.open(state_dir() / name, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600), "rb")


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
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0, start_new_session=True,
    )
    os.set_blocking(worker.stdin.fileno(), False)
    previous, worker_lease = worker_lease, values[b"AGENT_DESKTOP_LEASE_ID"]
    return previous is not None and previous != worker_lease


def kill_worker_group(process):
    # The worker leads its own process group, which also holds the
    # Playwright driver and anything agent code started.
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


@cache
def limit_frame_heap():
    # After the first large frame glibc can raise its dynamic mmap threshold,
    # keeping several frame-sized scratch buffers on the front's idle heap.
    if not any(k.startswith("MALLOC_") or k == "GLIBC_TUNABLES" for k in os.environ):
        import ctypes
        mmap_threshold = -3  # glibc M_MMAP_THRESHOLD in malloc.h
        ctypes.CDLL(None).mallopt(mmap_threshold, LARGE_REPLY)


def exchange(code, deadline):
    """Send one batch. Return (started, reply); reply is None if the worker exited."""
    try:
        # The unbuffered pipe can return a partial write or None. Don't
        # block on a frozen worker, or retry code it may have acted on.
        data = memoryview(json.dumps({"code": code}).encode() + b"\n")
        while data:
            if (remaining := deadline - time.monotonic()) <= 0:
                raise TimeoutError
            written = worker.stdin.write(data)
            if written:
                data = data[written:]
            elif not select.select([], [worker.stdin], [], remaining)[1]:
                raise TimeoutError
        del data
    except BrokenPipeError:
        return False, None
    fd = worker.stdout.fileno()
    buffer = bytearray()
    started = False
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            raise TimeoutError
        chunk = os.read(fd, 1 << 20)
        if not chunk:
            return started, None
        if len(buffer) < LARGE_REPLY <= len(buffer) + len(chunk):
            limit_frame_heap()
        # Split only new bytes. Large PNGs span many pipe reads and
        # partitioning the growing buffer copies the entire frame.
        while b"\n" in chunk:
            line, _, chunk = chunk.partition(b"\n")
            buffer.extend(line)
            message = json.loads(buffer)
            if not message.get("started"):
                return started, message
            started = True
            buffer.clear()
        buffer.extend(chunk)


def error(text):
    return dict(content=[dict(type="text", text=text)], isError=True)


def run_call(code, seconds, deadline, cancelled):
    global unreported_reset
    notice = None
    for _ in range(2):
        if worker is not None and worker.poll() is not None:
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
    content = [dict(type="text", text=text)] if text else []
    content.extend(dict(type="image", mimeType="image/png", data=data) for data in reply["images"])
    return dict(content=content, isError=reply["error"])


def run_batch(code, seconds, deadline, cancelled):
    try:
        check_open(cancelled)
        if time.monotonic() >= deadline:
            return error("An earlier call was still running, so this one did not start. Retry the call.")
        with open_lock("batch.lock") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("The desktop is busy. Retry after the current batch or takeover.") from None
            return run_call(code, seconds, deadline, cancelled)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as failure:
        return error(str(failure))


# One serial execution thread. Only the reader handles pings, new requests
# and cancellations. Queueing counts against the original caller's deadline.
pending = {}
queue = SimpleQueue()
output = threading.Lock()


def respond(serial, result=None, *, failure=None):
    message = dict(jsonrpc="2.0", id=serial)
    if failure:
        message["error"] = dict(code=failure[0], message=failure[1])
    else:
        message["result"] = result
    with output:
        print(json.dumps(message, separators=(",", ":")), flush=True)


def execute(serial, code, seconds, deadline, cancelled):
    global active
    with calls:
        if cancelled.is_set() or closing:
            return
        active = cancelled
    try:
        result = run_batch(code, seconds, deadline, cancelled)
    except Exception:
        # Never retry a batch after an unexpected failure. The code may have acted already.
        stop_worker()
        release_input()
        result = error("The Python worker failed. Variables were reset. Check windows() before retrying.")
    finally:
        with calls:
            active = None
            if not cancelled.is_set():
                del pending[serial]
        reap_idle_worker()
    if not cancelled.is_set() and not closing:
        respond(serial, result)


def serve_calls():
    while (request := queue.get()) is not None:
        execute(*request)
        del request


def cancel(serial):
    global unreported_reset
    with calls:
        cancelled = pending.pop(serial, None)
        if cancelled is None:
            return
        cancelled.set()
        process = worker
        if active is cancelled and process is not None:
            kill_worker_group(process)
            unreported_reset = True
    respond(serial, failure=(-32800, "Request cancelled"))


def dispatch(message, state):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        respond(None, failure=(-32600, "Invalid request"))
        return state
    method = message["method"]
    params = message.get("params", {})
    if "id" not in message:
        if method == "notifications/initialized":
            return "ready" if state != "new" else state
        if method == "notifications/cancelled" and isinstance(params, dict):
            target = params.get("requestId")
            if type(target) in (str, int):
                cancel(target)
        return state
    serial = message["id"]
    if type(serial) not in (str, int):
        respond(None, failure=(-32600, "Invalid request id"))
    elif not isinstance(params, dict):
        respond(serial, failure=(-32602, "Invalid request parameters"))
    elif method == "ping":
        respond(serial, {})
    elif method == "initialize" and state == "new":
        requested = params.get("protocolVersion")
        if not isinstance(requested, str) or not all(isinstance(params.get(k), dict)
                                                    for k in ("clientInfo", "capabilities")):
            respond(serial, failure=(-32602, "Invalid initialization"))
            return state
        respond(serial, dict(protocolVersion=requested if requested in VERSIONS else VERSIONS[-1],
                             capabilities={"experimental": {}, "tools": {"listChanged": False}},
                             serverInfo={"name": "pyautogui", "version": "1.0.0"}))
        return "negotiated"
    elif state != "ready":
        respond(serial, failure=(-32600, "Initialize the MCP session first"))
    elif method == "tools/list":
        respond(serial, {"tools": [TOOL]})
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments")
        if name != "python":
            respond(serial, error(f"Unknown tool: {name}"))
        elif not isinstance(args, dict) or args.keys() != {"code"} or not isinstance(args["code"], str):
            respond(serial, error("Input validation error: expected exactly one string argument 'code'."))
        else:
            seconds = call_seconds()
            with calls:
                if serial in pending:
                    respond(serial, failure=(-32600, "Duplicate request id"))
                else:
                    pending[serial] = threading.Event()
                    queue.put((serial, args["code"], seconds, time.monotonic() + seconds, pending[serial]))
    else:
        respond(serial, failure=(-32601, "Method not found"))
    return state


def terminate(signum, _frame):
    # Take the worker and the agent code it is running down with the front.
    process = worker
    if process is not None and process.returncode is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        if active is not None:
            release_input()
    os._exit(128 + signum)


def reap_idle_worker(*_signal):
    # A desktop stop leaves the front alive. Only this parent can reap its child.
    # While a call owns the worker, run_call tears down the entire process group.
    process = worker
    if process is not None and active is None:
        process.poll()


def requests():
    # SIGCHLD can arrive on the execution thread while stdin is idle. Wake
    # the main thread for Python's signal handlers even on a partial line.
    wake, notify = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
    signal.set_wakeup_fd(notify, warn_on_full_buffer=False)
    partial = bytearray()
    try:
        while True:
            ready, _, _ = select.select([0, wake], [], [])
            if wake in ready:
                os.read(wake, 4096)
            if 0 in ready:
                chunk = os.read(0, 65536)
                if not chunk:
                    return
                lines = chunk.split(b"\n")
                for line in lines[:-1]:
                    partial.extend(line)
                    yield partial
                    partial.clear()
                partial.extend(lines[-1])
    finally:
        signal.set_wakeup_fd(-1)
        os.close(wake)
        os.close(notify)


def main():
    global closing
    hold_known_client_lock()
    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGCHLD, reap_idle_worker)
    executor = threading.Thread(target=serve_calls)
    executor.start()
    state = "new"
    try:
        for line in requests():
            try:
                message = json.loads(line)
            except (ValueError, RecursionError):
                respond(None, failure=(-32700, "Parse error"))
                continue
            state = dispatch(message, state)
            del line, message
    finally:
        closing = True
        process = worker
        if process is not None:
            kill_worker_group(process)
        queue.put(None)
        executor.join()
        stop_worker()


if __name__ == "__main__":
    main()

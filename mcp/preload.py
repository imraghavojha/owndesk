"""Fork a clean worker per supervisor. No desktop input or task data in the parent."""
import ctypes
import fcntl
import os
from pathlib import Path
import selectors
import signal
import socket
import struct
import sys
import time


ROOT = Path(__file__).resolve().parent
RELEASE = ROOT.parent
PROGRAM = ROOT / "worker.py"
SOCKET = f"/run/user/{os.getuid()}/owndesk-workers-{RELEASE.name}.sock"


def peer(conn):
    pid, uid, _ = struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    if uid != os.getuid() or not Path(f"/proc/{pid}/exe").samefile(ROOT / "owndesk-mcp"):
        raise ValueError("Not an installed supervisor")
    return pid


def worker(channel, parent, cwd, program):
    # The supervisor sends its own environment directly to this process,
    # only after taking the batch lock and obtaining a private lease.
    if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid() != parent:
        os._exit(1)
    os.setpgid(0, 0)
    os.fchdir(cwd)
    os.dup2(channel.fileno(), 0)
    os.dup2(channel.fileno(), 1)
    os.closerange(3, 1 << 20)
    sys.argv = [str(PROGRAM), "preload"]
    exec(program, {"__name__": "__main__", "__file__": str(PROGRAM)})


def launch(control, program):
    front = peer(control)
    # A second socket carries the worker protocol. Verify both connections
    # belong to the same client. No other client's data enters the parent.
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind("")
        listener.listen(1)
        listener.settimeout(1)
        control.sendall(listener.getsockname()[1:])
        channel, _ = listener.accept()
    with channel:
        if peer(channel) != front:
            raise ValueError("Client changed")
        cwd = os.open(f"/proc/{front}/cwd", os.O_DIRECTORY | os.O_RDONLY)
        parent = os.getpid()
        try:
            pid = os.fork()
            if not pid:
                try:
                    worker(channel, parent, cwd, program)
                finally:
                    os._exit(0)
        finally:
            os.close(cwd)
        return pid


def retire(pid):
    # Unreaped children keep their PID reserved, including when a worker
    # was suspended, exited between calls, or never reached setpgid.
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        os.kill(pid, signal.SIGKILL)
    os.waitpid(pid, 0)


def serve(server, poll, program):
    last = time.monotonic()
    while len(poll.get_map()) > 1 or time.monotonic() - last < 180:
        if len(poll.get_map()) == 1 and (RELEASE.parent / "current").resolve() != RELEASE:
            break
        for key, _ in poll.select(5):
            last = time.monotonic()
            if key.fileobj is server:
                control, _ = server.accept()
                try:
                    control.settimeout(1)
                    pid = launch(control, program)
                    poll.register(control, selectors.EVENT_READ, pid)
                    control.sendall(b"+")
                except (OSError, ValueError):
                    if control in poll.get_map():
                        retire(poll.unregister(control).data)
                    control.close()
            else:
                with key.fileobj as control:
                    poll.unregister(control)
                    retire(key.data)
                    try:
                        control.sendall(b".")
                    except OSError:
                        pass  # Client disconnected without a shutdown request.


def main():
    # Import only trusted dependencies. Never open a display in the parent.
    import Xlib.display
    import Xlib.support.unix_connect
    # Display imports these the first time each worker connects.
    from Xlib.ext import composite, randr, record, shape, xinerama, xtest
    # Share the modules only. Each worker opens its own display and driver.
    from PIL import ImageGrab, PngImagePlugin
    import playwright.sync_api
    import subprocess
    import tempfile
    import threading
    import json
    import base64
    import traceback
    os.umask(0o077)
    pin = os.open(RELEASE, os.O_DIRECTORY | os.O_RDONLY)
    fcntl.flock(pin, fcntl.LOCK_SH | fcntl.LOCK_NB)
    program = compile(PROGRAM.read_bytes(), str(PROGRAM), "exec")
    with socket.socket(socket.AF_UNIX) as server, selectors.DefaultSelector() as poll:
        Path(SOCKET).unlink(missing_ok=True)
        server.bind(SOCKET)
        server.listen(32)
        poll.register(server, selectors.EVENT_READ)
        try:
            serve(server, poll, program)
        finally:
            Path(SOCKET).unlink(missing_ok=True)


if __name__ == "__main__":
    main()

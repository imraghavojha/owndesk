"""Exercise reclamation with actual sockets under an isolated temporary directory."""

from importlib.util import module_from_spec, spec_from_file_location
import errno
import os
import re
from pathlib import Path
from socket import AF_UNIX, socket
from tempfile import TemporaryDirectory
from unittest.mock import patch

spec = spec_from_file_location("cleanup", Path(__file__).resolve().parents[1] / "lib/stop-clean.py")
cleanup = module_from_spec(spec)
spec.loader.exec_module(cleanup)


def exercise(root):
    def redirect(path):
        if path.startswith("/tmp/.X"):
            return root / path[5:]
        return Path(path)

    dead = b"4294967295"  # Above Linux PID_MAX_LIMIT.
    live = str(os.getpid()).encode()
    lock = root / ".X20-lock"
    endpoint = root / ".X11-unix/X20"
    endpoint.parent.mkdir()
    with patch.object(cleanup, "Path", redirect):
        with socket(AF_UNIX) as server:
            server.bind(os.fspath(endpoint))
            server.listen()
            lock.write_bytes(dead)
            cleanup.reclaim_display(b":20")
            assert lock.is_file() and endpoint.is_socket(), "unlinked a live server with a stale lock"
        for value in (b"", b"0", live, b"  " + live + b"\n", dead + b"\nextra", dead + b" " * 100):
            lock.write_bytes(value)
            cleanup.reclaim_display(b":20")
            assert lock.read_bytes() == value and endpoint.is_socket()
        lock.write_bytes(dead)
        cleanup.reclaim_display(b":20", live)
        assert lock.is_file() and endpoint.is_socket(), "unlinked the wrong server at teardown"
        with patch.object(cleanup.os, "getuid", return_value=os.getuid() + 1):
            cleanup.reclaim_display(b":20")
        assert lock.is_file() and endpoint.is_socket()
        target = lock.rename(root / "other")
        lock.symlink_to(target)
        cleanup.reclaim_display(b":20")
        assert lock.is_symlink() and endpoint.is_socket()
        lock.unlink()
        target.rename(lock)
        endpoint.unlink()
        endpoint.symlink_to(lock)
        cleanup.reclaim_display(b":20")
        assert lock.is_file() and endpoint.is_symlink()
        endpoint.unlink()
        endpoint.touch()
        cleanup.reclaim_display(b":20")
        assert lock.is_file() and endpoint.is_file()
        endpoint.unlink()
        with socket(AF_UNIX) as server:
            server.bind(os.fspath(endpoint))
        cleanup.reclaim_display(b":20", dead)
        assert not lock.exists() and not endpoint.exists()
        lock.write_bytes(b" " + dead + b"\n")
        cleanup.reclaim_display(b":20")
        assert not lock.exists()


def check_membership(process):
    token = b"fedcba987654"
    runtime = b"/run/user/1000/agent-desktop-" + token
    group = b"0::/user.slice/agent-desktop@" + token + b".service"
    display = re.compile(rb"(?:unix)?:20(?:\.\d+)?")

    def belongs(data):
        (process / "environ").write_bytes(data)
        return cleanup.desktop_membership(process, token, group, runtime, display)

    (process / "cgroup").write_bytes(b"0::/user.slice/session-2.scope\n")
    marker = b"AGENT_DESKTOP_TOKEN=" + token + b"\0"
    assert belongs(b"OTHER=data\0") is None
    assert belongs(b"NOT_DISPLAY=:20\0") is None
    assert belongs(b"DISPLAY=:201\0") is None
    assert belongs(b"DISPLAY=:20.0\0") is False
    assert belongs(b"XAUTHORITY=" + runtime + b"/Xauthority\0") is False
    assert belongs(marker) is False
    assert belongs(marker + b"DISPLAY=unix:20.0\0") is True
    (process / "cgroup").write_bytes(group + b"/.control\n")
    assert belongs(b"") is True
    (process / "cgroup").write_bytes(group.replace(token, b"123456789abc") + b"\n")
    assert belongs(marker + b"DISPLAY=:20\0") is None


def check_pid_races(root):
    process = root / "123456789"
    process.mkdir()
    (process / "comm").write_text("example")
    with patch.object(cleanup, "Path", return_value=root), patch.object(cleanup, "desktop_membership") as member, \
            patch.object(cleanup.os, "pidfd_open") as pin, patch.object(cleanup.signal, "pidfd_send_signal") as send:
        def scan():
            return cleanup.scan(b"token", None, b"runtime", None, False, set(), set())

        member.return_value = None
        assert not scan()
        pin.assert_not_called()
        member.return_value = True
        pin.side_effect = OSError(errno.EINVAL, "invalid PID")
        assert scan(), "the next scan must recheck a transient failure"
        pin.side_effect = lambda pid: os.open(os.devnull, os.O_RDONLY)
        member.side_effect = [True, None]
        assert scan()
        send.assert_not_called()
        member.side_effect = [True, True]
        assert scan()
        send.assert_called_once()


with TemporaryDirectory() as folder:
    check_pid_races(Path(folder))
    check_membership(Path(folder))
    exercise(Path(folder))

print("PASS display cleanup preserves live, unrelated and ambiguous endpoints")

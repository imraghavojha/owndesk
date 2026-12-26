"""Ownership, integrity and lock rules shared by selection and release collection."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

from host import ROOT, UNITS, config_home
from prune import has_mount

NAME = re.compile(r"[0-9a-f]{4,40}")
FORMAT = "owndesk-release-v1"


class Unsafe(Exception):
    pass


def check_prefix(path, *, upgrade=False):
    path = Path(os.path.abspath(path))
    home = Path.home()
    if path.is_symlink() or not re.fullmatch(r"[a-zA-Z0-9_./ -]+", str(path)):
        raise Unsafe("Unsupported or linked install prefix.")
    path = path.resolve()
    reserved = [home / name for name in (".codex", ".claude", ".claude-cliproxy", "Downloads",
                                         ".local/share/agent-desktop", ".local/state/agent-desktop")]
    reserved.extend((config_home() / "systemd/user", Path("/usr/local/bin")))
    if (home.is_relative_to(path) or ROOT.is_relative_to(path) and not (ROOT / ".complete").is_file()
            or any(path.is_relative_to(p.resolve()) for p in reserved)):
        raise Unsafe("Reserved install prefix.")
    if path.exists():
        info = path.stat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
            raise Unsafe("Use an installation directory owned by the desktop account.")
        if info.st_mode & 0o022:
            # A default ACL can override the legacy installer's umask. Allow
            # only the conventional prefix and only during migration. The
            # installer must check the old source and privatize it under lock.
            current = selector(path, "current") if upgrade and path == (home / ".local/lib/owndesk").resolve() else None
            if current is None or (current / ".complete").stat().st_size != 0:
                raise Unsafe("Use an installation directory without group or other write access.")
    return path


@contextmanager
def locked(path, *, directory=True, wait=0, shared=False):
    flags = os.O_NOFOLLOW | os.O_CLOEXEC
    flags |= os.O_DIRECTORY if directory else os.O_RDWR | os.O_CREAT | os.O_NONBLOCK
    fd = os.open(path, flags, 0o600)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or not (directory or stat.S_ISREG(info.st_mode)):
            raise Unsafe("Unexpected lock owner or type.")
        end = time.monotonic() + wait
        while True:
            try:
                fcntl.flock(fd, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= end:
                    raise
                time.sleep(.05)
        if not os.path.samestat(info, path.lstat()):
            raise Unsafe("Lock target changed.")
        yield info
    finally:
        os.close(fd)


def allocation(runtime):
    return locked(runtime / "agent-desktops.lock", directory=False, wait=10)


def selector(prefix, name, *, required=False):
    path = prefix / name
    if not os.path.lexists(path) and not required:
        return None
    if path.is_symlink():
        target = os.readlink(path)
        if NAME.fullmatch(target):
            release = prefix / target
            if not release.is_symlink() and release.is_dir() and regular(release / ".complete"):
                return release
    raise Unsafe(f"Invalid {name} release selector. Inspect the installation before proceeding.")


def regular(path):
    return not path.is_symlink() and path.is_file() and path.stat().st_uid == os.getuid()


def check_layout(release, *, rust=True):
    if release.is_symlink() or not release.is_dir() or not NAME.fullmatch(release.name):
        raise Unsafe("Unexpected release directory.")
    commands = ["bin/agent-desktop", "lib/session"] + (["mcp/owndesk-mcp"] if rust else [])
    files = [*commands, "mcp/server.py", "mcp/.venv/.runtime-ready", *("systemd/" + name for name in UNITS)]
    if (any((release / name).is_symlink() for name in
            ("bin", "lib", "systemd", "mcp", "mcp/.venv", "mcp/.venv/bin"))
            or not all(regular(release / name) for name in files)
            or not all(os.access(release / name, os.X_OK) for name in commands)
            or not (release / "mcp/.venv/bin/python").is_file()
            or not os.access(release / "mcp/.venv/bin/python", os.X_OK)):
        raise Unsafe("Incomplete release. Keep it for inspection and install a clean revision.")


def fingerprint(release):
    """Include extra files, empty directories, modes and link text. Never traverse a link."""
    if has_mount(release):
        raise Unsafe("Release contains a mount.")
    digest = hashlib.sha256()
    size = 0

    def visit(directory):
        nonlocal size
        before = directory.lstat()
        for entry in sorted(directory.iterdir()):
            if directory == release and entry.name in (".complete", ".pin"):
                continue
            info = entry.lstat()
            if info.st_uid != os.getuid() or info.st_dev != before.st_dev:
                raise Unsafe("Foreign release entry.")
            digest.update(os.fsencode(entry.relative_to(release)) + b"\0")
            digest.update(f"{info.st_mode}:".encode())
            if stat.S_ISDIR(info.st_mode):
                visit(entry)
            elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                size += info.st_size
                digest.update(f"{info.st_size}:".encode())
                with open(entry, "rb", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK)) as f:
                    if not os.path.samestat(info, os.fstat(f.fileno())):
                        raise Unsafe("File replaced while checking a release.")
                    for block in iter(lambda: f.read(1024 * 1024), b""):
                        digest.update(block)
                    if info.st_ctime_ns != os.fstat(f.fileno()).st_ctime_ns:
                        raise Unsafe("File changed while checking a release.")
            elif stat.S_ISLNK(info.st_mode) and entry.is_relative_to(release / "mcp/.venv"):
                digest.update(os.fsencode(os.readlink(entry)) + b"\0")
            else:
                raise Unsafe("Unexpected release entry.")
        if directory.lstat().st_ctime_ns != before.st_ctime_ns:
            raise Unsafe("Directory changed while checking a release.")

    visit(release)
    return digest.hexdigest(), size


def seal(release, commit):
    check_layout(release)
    tree, _ = fingerprint(release)
    with (release / ".complete").open("x") as marker:
        json.dump({"format": FORMAT, "commit": commit, "tree": tree}, marker, sort_keys=True)
        marker.write("\n")


def verify(release, *, commit=None):
    check_layout(release)
    marker = release / ".complete"
    if not regular(marker) or marker.stat().st_size > 512:
        raise Unsafe("Missing or malformed completion marker.")
    try:
        record = json.loads(marker.read_bytes())
        revision = record["commit"]
        if (set(record) != {"format", "commit", "tree"} or record["format"] != FORMAT
                or not isinstance(revision, str) or not re.fullmatch("[a-f0-9]{40}", revision)
                or not revision.startswith(release.name) or (commit and revision != commit)):
            raise Unsafe("Wrong release revision or format.")
    except (KeyError, TypeError, ValueError) as exc:
        raise Unsafe("Invalid completion record.") from exc
    tree, size = fingerprint(release)
    if tree != record["tree"]:
        raise Unsafe("Release contents differ from the installed manifest.")
    return size

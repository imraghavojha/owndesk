"""Check a published desktop without starting a service or connecting to it."""
import os
from pathlib import Path
import re
import stat
import sys


def owned(path, kind=stat.S_ISREG):
    info = path.lstat()
    if not kind(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError("unexpected owner or file type")
    return info


def metadata(path, limit):
    """Bound a published record even if a concurrent stop replaces its path."""
    before = owned(path)
    if before.st_size > limit:
        raise ValueError("oversized record")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not os.path.samestat(before, os.fstat(fd)):
            raise ValueError("replaced record")
        data = os.read(fd, limit + 1)
        if len(data) != before.st_size or os.fstat(fd).st_ctime_ns != before.st_ctime_ns:
            raise ValueError("changed record")
    finally:
        os.close(fd)
    return data.decode("ascii"), before


def listening(paths):
    # A socket inode can outlive its listener. Inspect only the kernel table,
    # without opening an X client or waking a socket-activated app launcher.
    with open("/proc/net/unix", "rb") as sockets:
        for line in sockets:
            fields = line.rstrip(b"\n").split(None, 7)
            if len(fields) == 8 and fields[3:6] == [b"00010000", b"0001", b"01"]:
                paths.discard(fields[7])
                if not paths:
                    return True
    return False


def published(runtime, x11=Path("/tmp/.X11-unix")):
    try:
        directory = owned(runtime, stat.S_ISDIR)
        if directory.st_mode & 0o077:
            return None
        lease = owned(runtime / "lease")
        owned(runtime / "apps.sock", stat.S_ISSOCK)
        if not owned(runtime / "Xauthority").st_size:
            return None
        record, info = metadata(runtime / "display", 256)
        display, bus = record.splitlines()
        if not re.fullmatch(r":[2-9][0-9]", display):
            return None
        screen = x11 / ("X" + display[1:])
        owned(screen, stat.S_ISSOCK)
        reservation = runtime / "display-reservation"
        if os.path.lexists(reservation) and metadata(reservation, 8)[0] != display + "\n":
            return None
        match = re.fullmatch(r"unix:(path|abstract)=(/tmp/dbus-[a-zA-Z0-9]+),guid=[0-9a-f]{32}", bus)
        if not match:
            return None
        address = match[2]
        if match[1] == "abstract":
            address = "@" + address
        else:
            owned(Path(address), stat.S_ISSOCK)
        if not listening({os.fsencode(screen), os.fsencode(runtime / "apps.sock"), os.fsencode(address)}):
            return None
        latest = (runtime / "display").lstat()
        if (os.path.samestat(directory, runtime.lstat()) and os.path.samestat(lease, (runtime / "lease").lstat())
                and os.path.samestat(info, latest) and info.st_ctime_ns == latest.st_ctime_ns):
            return display, bus
    except (OSError, ValueError):
        pass
    return None


def ready(runtime, x11=Path("/tmp/.X11-unix")):
    return published(runtime, x11) is not None


def shell_display(runtime, x11=Path("/tmp/.X11-unix")):
    pair = published(runtime, x11)
    if not pair:
        return 1
    print(*pair, sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(shell_display(Path(sys.argv[1])))

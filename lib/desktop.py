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


def ready(runtime, x11=Path("/tmp/.X11-unix")):
    try:
        if owned(runtime, stat.S_ISDIR).st_mode & 0o077:
            return False
        owned(runtime / "lease")
        owned(runtime / "apps.sock", stat.S_ISSOCK)
        if not owned(runtime / "Xauthority").st_size or owned(runtime / "display").st_size > 256:
            return False
        display, bus = (runtime / "display").read_text(encoding="ascii").splitlines()
        if not re.fullmatch(r":[2-9][0-9]", display):
            return False
        screen = x11 / ("X" + display[1:])
        owned(screen, stat.S_ISSOCK)
        reservation = runtime / "display-reservation"
        if os.path.lexists(reservation):
            if owned(reservation).st_size > 8 or reservation.read_text() != display + "\n":
                return False
        match = re.fullmatch(r"unix:(path|abstract)=(/tmp/dbus-[a-zA-Z0-9]+),guid=[0-9a-f]{32}", bus)
        if not match:
            return False
        address = match[2]
        if match[1] == "abstract":
            address = "@" + address
        else:
            owned(Path(address), stat.S_ISSOCK)
        return listening({os.fsencode(screen), os.fsencode(runtime / "apps.sock"), os.fsencode(address)})
    except (OSError, ValueError):
        return False


if __name__ == "__main__":
    sys.exit(0 if ready(Path(sys.argv[1])) else 1)

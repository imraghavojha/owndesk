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
        owned(x11 / ("X" + display[1:]), stat.S_ISSOCK)
        match = re.fullmatch(r"unix:(path|abstract)=(/tmp/dbus-[a-zA-Z0-9]+),guid=[0-9a-f]{32}", bus)
        if not match:
            return False
        if match[1] == "abstract":
            with open("/proc/net/unix", encoding="ascii", errors="replace") as sockets:
                return any(line.rstrip().endswith(" @" + match[2]) for line in sockets)
        owned(Path(match[2]), stat.S_ISSOCK)
        return True
    except (OSError, ValueError):
        return False


if __name__ == "__main__":
    sys.exit(0 if ready(Path(sys.argv[1])) else 1)

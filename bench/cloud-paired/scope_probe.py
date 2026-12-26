"""A minimal MCP write with the same client inside and outside the user manager."""
import json
from pathlib import Path
import sys

from client import Desktop
from metrics import Failure, HOME, UID, limits, require
from tasks import file_grade


def reason(exc):
    return str(exc) if isinstance(exc, Failure) else type(exc).__name__


def probe(mode, arm="own"):
    require(arm in ("own", "opt", "t3") and HOME == Path("/home/lab" + arm), "test-user")
    require(mode in ("plain", "scoped", "ssh", "ssh-scoped"), "placement")
    membership = Path("/proc/self/cgroup").read_text().strip()
    row = dict(event="placement", arm=arm, mode=mode, delegated=f"/user@{UID}.service/" in membership,
               scope=membership.endswith(".scope"), session="/session-" in membership, calls=[], ok=False)
    path = HOME / f"place-{mode}.txt"
    path.touch(exist_ok=False)
    desk = Desktop(arm, "lab-place-" + mode, 2, row["calls"])
    try:
        if mode.endswith("scoped"):
            row["limits"] = limits(arm)
        desk.start()
        desk.screen()
        row["display"] = desk.display
        desk.launch(path)
        desk.keys(("test",), "ctrl+s", stage="submit")
        file_grade(row, "note", path, "test")
        row["ok"] = True
    except Exception as exc:
        row["error"] = reason(exc)
    finally:
        try:
            desk.stop()
        except Exception as exc:
            row["cleanup_error"] = reason(exc)
        print(json.dumps(row))
    return int(not row["ok"] or "cleanup_error" in row)


if __name__ == "__main__":
    sys.exit(probe(*sys.argv[1:]))

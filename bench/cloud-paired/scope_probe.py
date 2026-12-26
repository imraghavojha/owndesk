"""Client placement control. The outer process is a local sudo child, not an SSH session."""
import json
from pathlib import Path
import sys

from client import Desktop
from metrics import Failure, HOME, UID
from tasks import file_grade


def probe(mode):
    membership = Path("/proc/self/cgroup").read_text()
    row = dict(event="placement", mode=mode, delegated=f"/user@{UID}.service/" in membership,
               scope=membership.strip().endswith(".scope"), calls=[], ok=False)
    path = HOME / f"place-{mode}.txt"
    path.touch(exist_ok=False)
    desk = Desktop("own", "lab-place-" + mode, 2, row["calls"])
    try:
        desk.start()
        desk.screen()
        desk.launch(path)
        desk.keys(("test",), "ctrl+s", stage="submit")
        file_grade(row, "note", path, "test")
        row["ok"] = True
    except Exception as exc:
        row["error"] = str(exc) if isinstance(exc, Failure) else type(exc).__name__
    finally:
        desk.stop()
        print(json.dumps(row))
    return int(mode == "scoped" and not row["ok"])


if __name__ == "__main__":
    sys.exit(probe(sys.argv[1]))

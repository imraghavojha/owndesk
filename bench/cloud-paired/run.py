"""Validate a real MCP-to-editor round trip before benchmarking."""
import json
import sys
import time

from client import Desktop, until
from metrics import HOME, Failure, limits, snapshot
from schedule import PLAN


def smoke(arm, seed):
    row = dict(event="smoke", arm=arm, seed=seed, limits=limits(arm), calls=[], passed=False)
    file = HOME / f"note-{seed}.txt"
    file.touch(exist_ok=False)
    value = f"Lake-{seed}"
    desk = Desktop(arm, "lab-smoke", 2, row["calls"])
    try:
        desk.start()
        desk.screen()
        desk.launch(file)
        desk.keys((value,), "ctrl+s", stage="save")
        until(lambda: file.read_text().rstrip("\n") == value, "readback")
        row["passed"] = True
    except Exception as exc:
        row["error"] = str(exc) if isinstance(exc, Failure) else type(exc).__name__
    finally:
        row["snapshot"] = snapshot()
        try:
            desk.stop()
        finally:
            data = json.dumps(row)
            print(data)
            (HOME / "results.jsonl").write_text(data + "\n")
    return int(not row["passed"])


if __name__ == "__main__":
    assert PLAN["suite"] == "smoke"
    sys.exit(smoke(sys.argv[1], int(sys.argv[2])))

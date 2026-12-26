"""Separate native slot policy probe. Neither 'started' nor 'queued' earns a task."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
import time

from client import CLI, Desktop
from metrics import Failure, milliseconds, now, require
from site_fixture import Ticket
from tasks import file_grade, setup


def check(lab):
    tickets = [Ticket(lab.seed, "admission", 2, i) for i in range(3)]
    desks = [Desktop(lab.arm, "lab-" + t.tag, 2, []) for t in tickets]
    row = dict(task="admission", n=2, ok=False, calls=[d.calls for d in desks])
    started = set()

    def write(i):
        d, t = desks[i], tickets[i]
        started.add(i)
        d.start()
        d.screen()
        if i == 2:
            row["ready_ms"] = milliseconds(start)
        d.launch(t.note)
        d.keys((t.item,), "ctrl+s", stage="admission")
        file_grade(row, f"editor{i}", t.note, t.item)

    def request():
        if lab.arm != "t3":
            # This product exposes queuing as a public lifecycle command.
            result = subprocess.run([CLI, "start", "--wait", "30"], env=desks[2].env,
                                    capture_output=True, timeout=50)
            row["queued"] = b"Waiting for a desktop slot" in result.stderr
            require(result.returncode == 0 and row["queued"], "native-admission")
        write(2)
        row["verified_ms"] = milliseconds(start)

    try:
        for t in tickets:
            setup(t, "native")
        write(0)
        write(1)
        with ThreadPoolExecutor(1) as pool:
            start = now()
            pending = pool.submit(request)
            time.sleep(1)
            row["release_ms"] = milliseconds(start)
            lab.stop(desks[0], "admission", 2, 0)
            started.discard(0)
            pending.result()
        require(lab.arm == "t3" or row["ready_ms"] > row["release_ms"], "cap")
        desks[1].focus(tickets[1].note.name)
        desks[1].keys(("x",), "ctrl+s", stage="survivor")
        file_grade(row, "untouched", tickets[1].note, tickets[1].item + "x")
        row["ok"] = True
    except Exception as exc:
        row["error"] = str(exc) if isinstance(exc, Failure) else type(exc).__name__
    finally:
        for i in sorted(started):
            lab.stop(desks[i], "admission", 2, i)
        lab.emit("admission", **row)

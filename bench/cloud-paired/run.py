"""Run one arm on a fresh disposable account. No user data or model access."""
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
import threading
import time

from client import Desktop, token
from fields import TOOLKITS
from metrics import HOME, Failure, counters, limits, milliseconds, now, require, snapshot, spent
from schedule import PLAN, cells
from site_fixture import Site, Ticket
from tasks import TASKS, setup, work


def reason(exc):
    return str(exc) if isinstance(exc, Failure) else type(exc).__name__


def activation(desk):
    if not desk or not desk.display:
        return None
    props = subprocess.run(["systemctl", "--user", "show",
                            "-p", "InactiveExitTimestampMonotonic,ActiveEnterTimestampMonotonic",
                            "agent-desktop@" + token(desk.thread) + ".service"],
                           text=True, capture_output=True, timeout=4)
    if props.returncode:
        return None
    data = dict(line.split("=", 1) for line in props.stdout.splitlines())
    try:
        return (int(data["ActiveEnterTimestampMonotonic"]) - int(data["InactiveExitTimestampMonotonic"])) / 1000
    except (KeyError, ValueError):
        return None


def switcher_config(desk):
    """Check the generated XML after the timed batch, before desktop stop."""
    import hashlib
    import xml.etree.ElementTree as ET
    from pathlib import Path
    from metrics import UID

    if not desk or not desk.display:
        return None
    path = Path(f"/run/user/{UID}/agent-desktop-{token(desk.thread)}/openbox-rc.xml")
    try:
        data = path.read_bytes()
        actions = [node for node in ET.fromstring(data).findall(".//{*}action")
                   if node.get("name") in ("NextWindow", "PreviousWindow")]
        pid_file = path.with_name("manager")
        managed = False
        if pid_file.exists():
            pid = int(pid_file.read_text())
            group = Path(f"/proc/{pid}/cgroup").read_text().strip()
            managed = group.endswith(f"/agent-desktop@{token(desk.thread)}.service")
        return dict(managed=managed, sha256=hashlib.sha256(data).hexdigest(), actions=[node.get("name") for node in actions],
                    noninteractive=[node.findtext("{*}interactive") == "no" for node in actions])
    except (OSError, ET.ParseError) as exc:
        return dict(probe_error=type(exc).__name__)


class Lab:
    def __init__(self, arm, seed):
        self.arm, self.seed = arm, seed
        self.failures = 0
        self.mutex = threading.Lock()
        self.file = (HOME / "results.jsonl").open("x")
        self.site = Site()
        self.emit("begin", limits=limits(arm), suite=PLAN["suite"], empty=snapshot(),
                  wait_for_paint=PLAN.get("wait_for_paint", False))

    def emit(self, event, **values):
        record = dict(event=event, arm=self.arm, seed=self.seed, **values)
        with self.mutex:
            print(json.dumps(record, separators=(",", ":")), file=self.file, flush=True)
            if values.get("error"):
                self.failures += 1
                print("FAIL", event, values.get("task"), values.get("n"), values.get("i"), values["error"])

    def stop(self, desk, task, n, i):
        t = now()
        result = {}
        try:
            result["disconnect_ms"] = desk.stop()
        except Exception as exc:
            result["error"] = reason(exc)
        self.emit("stop", task=task, n=n, i=i, ms=milliseconds(t), **result)

    def cell(self, task, n, tickets, previous=None):
        """Cold parallel starts. Queue jobs all arrive at t0, first available worker admits next."""
        total = len(tickets)
        rows = [dict(task=task, n=n, i=i, tag=t.tag, calls=[], ok=False) for i, t in enumerate(tickets)]
        desks = [None] * total
        self.emit("plan", task=task, n=n, total=total)
        stats = {}
        wave = threading.Event()
        sample_lock = threading.Lock()
        print("BATCH", self.arm, task, n, total)

        def attempt(i):
            row, ticket = rows[i], tickets[i]
            begin = now()
            row["admit_ms"] = milliseconds(start)
            try:
                if previous is not None:
                    require(previous[i]["ok"], "enrollment-failed")
                desk = desks[i] = Desktop(self.arm, f"lab-{ticket.tag}", n, row["calls"])
                desk.start()
                row["connect_ms"] = milliseconds(begin)
                desk.screen()
                row["display"] = desk.display
                row["screen_ms"] = milliseconds(begin)
                work(desk, ticket, row, self.site, begin)
                require(now() <= desk.deadline, "budget")
                row["ok"] = True
            except Exception as exc:
                row["error"] = reason(exc)
                # Diagnose only after failure, without a second attempt.
                if desks[i] and desks[i].display:
                    try:
                        title = desks[i].read("xdotool", "getactivewindow", "getwindowname")
                        row["foreground"] = dict(ours=ticket.tag in title, editor="Mousepad" in title,
                                                 chrome="Chrome" in title, hold="-hold.txt" in title)
                    except Exception as probe:
                        row["probe_error"] = reason(probe)
            row["elapsed_ms"] = milliseconds(begin)
            row["finish_ms"] = milliseconds(start)
            if task in ("form", "tools", "return", "visit", "mixed"):
                row["site"] = ticket.grade()
            self.emit("trial", **row)
            if task == "queue" and desks[i] is not None:
                if not wave.is_set():
                    with sample_lock:
                        if not wave.is_set():
                            wave.set()
                            stats["snapshot"] = snapshot()
                self.stop(desks[i], task, n, i)

        with ThreadPoolExecutor(max_workers=n) as pool:
            before = counters()
            start = now()
            list(pool.map(attempt, range(total)))
            end = milliseconds(start)
            usage = spent(before)
            if task != "queue":
                stats["snapshot"] = snapshot()
                if self.arm != "t3":
                    stats["activation_ms"] = [activation(d) for d in desks]
                if self.arm == "box" and PLAN.get("noninteractive"):
                    stats["switchers"] = [switcher_config(d) for d in desks]
                if task in ("idle", "form"):
                    time.sleep(4)
                    base = counters()
                    t = now()
                    time.sleep(8)
                    stats["idle"] = dict(ms=milliseconds(t), cpu=spent(base), snapshot=snapshot())
                retiring = now()
                cleanup = counters()
                list(pool.map(lambda i: self.stop(desks[i], task, n, i),
                              [i for i in range(total) if desks[i] is not None]))
                stats.update(stop_ms=milliseconds(retiring), stop_cpu=spent(cleanup))
        self.emit("batch", task=task, n=n, total=total, passed=sum(r["ok"] for r in rows),
                  wall_ms=end, cpu=usage, **stats)
        return rows

    def play(self):
        tasks = TASKS + TOOLKITS if PLAN.get("fields") else TASKS
        for task, n in cells(self.seed, tasks):
            tickets = [Ticket(self.seed, task, n, i) for i in range(n * (3 if task == "queue" else 1))]
            for ticket in tickets:
                setup(ticket, task)
            rows = self.cell(task, n, tickets)
            if task == "return":
                self.cell("visit", n, tickets, previous=rows)

        from admission import check
        check(self)

    def run(self):
        try:
            self.play()
        finally:
            self.site.shutdown()
            self.site.server_close()
        self.emit("end", failures=self.failures, after=snapshot())
        self.file.close()
        print(self.arm, "failures", self.failures)
        return int(bool(self.failures))


if __name__ == "__main__":
    sys.exit(Lab(sys.argv[1], int(sys.argv[2])).run())

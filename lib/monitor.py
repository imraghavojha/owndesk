"""Snapshot only. Never select a thread, enter a desktop, lock a slot or read log messages."""
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from desktop import owned, ready
from host import DEFAULT_PREFIX, ROOT, RUNTIME, capacity, ctl, manager_env, run, space
from network import Parser, SSH_FIX, options, ssh, ssh_failure

UNIT = re.compile(r"agent-desktop@([0-9a-f]{12})\.service")
STATES = ("active", "activating", "reloading", "deactivating", "queued")
FAILURES = ("exit-code", "signal", "core-dump", "timeout", "oom-kill", "resources", "watchdog",
            "protocol", "start-limit-hit", "failed", "dependency", "other")
REMOTE = 'exec "$HOME/.local/lib/owndesk/current/bin/agent-desktop" monitor --json'
FIXES = dict(SSH_FIX, manager="Check systemctl --user and the user bus with agent-desktop doctor.")
BASE = {"schema": 1, "command": "monitor"}


def error(code):
    return dict(BASE, ok=False, error=code, fix=FIXES[code])


def number(value):
    if isinstance(value, str) and re.fullmatch("[0-9]{1,18}", value):
        return int(value)
    return None


def mib(value):
    n = number(value)
    return n // 2**20 if n is not None else None


def age(now, stamp):
    return max(0, int(now - stamp))


def waiting(runtime, now):
    ages = []
    for path in runtime.glob("agent-desktop-wait.*"):
        try:
            info = owned(path)
            if info.st_size > 48:
                continue
            pid, start = path.read_text().split()
            if not number(pid):
                continue
            task = Path("/proc") / pid
            identity = (task / "stat").read_bytes().rsplit(b") ", 1)[1].split()
            if (identity[0] != b"Z" and identity[19] == start.encode()
                    and task.stat().st_uid == os.getuid()):
                ages.append(age(now, info.st_mtime))
        except (OSError, ValueError, IndexError):
            continue
    return len(ages), max(ages, default=None)


def failures(now):
    # Match indexed result fields first. Expanding a unit glob scans historical
    # names and can exhaust the deadline before the first record on a busy host.
    # Read only routing and result fields. Never return unit names or messages.
    fields = ("UNIT_RESULT", "SERVICE_RESULT", "JOB_RESULT")
    matches = []
    for field in fields:
        if matches:
            matches.append("+")
        matches.extend(f"{field}={reason}" for reason in FAILURES)
    result = run(["journalctl", "--user", "--no-pager", "--since=-1h", "--lines=100",
                  "--output=json", "--output-fields=USER_UNIT,_SYSTEMD_USER_UNIT," + ",".join(fields),
                  *matches],
                 env=manager_env(), timeout=2)
    if result.code:
        return None
    rows = []
    for line in result.out.splitlines():
        try:
            event = json.loads(line)
            unit = event.get("USER_UNIT", event.get("_SYSTEMD_USER_UNIT"))
            if not isinstance(unit, str) or not (UNIT.fullmatch(unit) or unit == "agent-desktop-reaper.service"):
                continue
            reason = next((event.get(key) for key in fields if event.get(key) in FAILURES), None)
            stamp = number(event.get("__REALTIME_TIMESTAMP"))
            if stamp and reason in FAILURES:
                rows.append({"result": reason, "age_s": age(now, stamp / 1e6)})
        except (ValueError, AttributeError, RecursionError):
            continue
    return rows[-10:][::-1]


def resources(pool):
    values = {}
    try:
        for key, value in re.findall(r"^(MemAvailable|SwapFree):\s+(\d+) kB",
                                     Path("/proc/meminfo").read_text(), re.M):
            values[key] = int(value) // 1024
    except OSError:
        pass
    home = space(Path.home() / ".local/share/agent-desktop") or {}
    prefix = ROOT.parent if (ROOT / ".complete").is_file() else DEFAULT_PREFIX
    return {"cpu_count": len(os.sched_getaffinity(0)), "load1_x100": round(os.getloadavg()[0] * 100),
            "memory_available_mib": values.get("MemAvailable"), "swap_free_mib": values.get("SwapFree"),
            "data_free_mib": home.get("free_mib"), "data_free_inodes": home.get("free_inodes"),
            "release_free_mib": (space(prefix) or {}).get("free_mib"),
            "pool_memory_mib": mib(pool.get("MemoryCurrent")), "pool_limit_mib": mib(pool.get("MemoryMax"))}


def snapshot(runtime=RUNTIME):
    jobs = ctl("list-jobs", "--no-legend", "--plain", "agent-desktop@*.service", runtime=runtime)
    if jobs.code:
        return error("manager")
    listing = ctl("show", "-p", "Id,ActiveState,Result,MemoryCurrent,TasksCurrent,MemoryMax",
                  "agent-desktop@*.service", "agent-desktops.slice", runtime=runtime)
    if listing.code:
        return error("manager")
    units, pool, failed = {}, {}, 0
    for line in jobs.out.splitlines():
        fields = line.split()
        if len(fields) >= 3 and (match := UNIT.fullmatch(fields[1])) and fields[2] == "start":
            units[match[1]] = {"ActiveState": "queued"}
    for block in listing.out.split("\n\n"):
        props = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        if props.get("Id") == "agent-desktops.slice":
            pool = props
        match = UNIT.fullmatch(props.get("Id", ""))
        if not match:
            continue
        status = props.get("ActiveState")
        if status in STATES:
            units[match[1]] = props
        elif status == "failed":
            failed += 1
    now = time.time()
    desktops = []
    for token, unit in sorted(units.items()):
        folder = runtime / f"agent-desktop-{token}"
        try:
            lease_age = None if folder.is_symlink() else age(now, owned(folder / "lease").st_mtime)
        except (OSError, ValueError):
            lease_age = None
        state = unit["ActiveState"]
        desktops.append({"state": state, "ready": state == "active" and ready(folder),
                         "lease_age_s": lease_age, "memory_mib": mib(unit.get("MemoryCurrent")),
                         "tasks": number(unit.get("TasksCurrent"))})
    count, oldest = waiting(runtime, now)
    cap, valid = capacity()
    queue = {"capacity": cap, "occupied": len(desktops), "waiting": count, "oldest_wait_s": oldest,
             "starting": sum(d["state"] in ("queued", "activating") for d in desktops),
             "stopping": sum(d["state"] == "deactivating" for d in desktops)}
    return dict(BASE, ok=True, queue=queue, capacity_valid=valid, desktops=desktops, resources=resources(pool),
                failed_units=failed, recent_failures=failures(now))


def counts(row, keys):
    return (type(row) is dict and row.keys() == set(keys.split()) and
            all(v is None or (type(v) is int and 0 <= v < 2**63) for v in row.values()))


def validate(data):
    """Treat SSH stdout as untrusted. No banner, extra keys or arbitrary strings may escape."""
    if (type(data) is not dict or type(data.get("schema")) is not int
            or any(data.get(k) != v for k, v in BASE.items()) or data.get("ok") is not True
            or set(data) != set(BASE) | {"ok", "queue", "desktops", "resources", "failed_units",
                                        "capacity_valid", "recent_failures"}):
        return False
    if (not counts(data["queue"], "capacity occupied waiting oldest_wait_s starting stopping")
            or type(data["capacity_valid"]) is not bool or type(data["failed_units"]) is not int
            or not 0 <= data["failed_units"] < 2**31
            or not counts(data["resources"], "cpu_count load1_x100 memory_available_mib swap_free_mib "
                          "data_free_mib data_free_inodes release_free_mib pool_memory_mib pool_limit_mib")):
        return False
    rows = data["desktops"]
    if type(rows) is not list or len(rows) > 80 or data["queue"]["occupied"] != len(rows):
        return False
    for d in rows:
        if (type(d) is not dict or d.get("state") not in STATES or type(d.get("ready")) is not bool
                or not counts({k: v for k, v in d.items() if k not in ("state", "ready")},
                              "lease_age_s memory_mib tasks")):
            return False
    recent = data["recent_failures"]
    return recent is None or (type(recent) is list and len(recent) <= 10 and all(
        type(row) is dict and set(row) == {"result", "age_s"} and row["result"] in FAILURES
        and type(row["age_s"]) is int and 0 <= row["age_s"] < 2**63 for row in recent))


def remote(args):
    result = ssh(args, REMOTE)
    kind = ssh_failure(result)
    if kind:
        return error(kind)
    try:
        data = json.loads(result.out)
        if validate(data):
            return data
    except (ValueError, RecursionError):
        pass
    return error("invalid")


def render(data):
    if not data["ok"]:
        return f'{data["error"]}  {data["fix"]}'

    def fields(row):
        return " ".join(f"{k}={v if v is not None else '-'}" for k, v in row.items())

    lines = ["queue " + fields(data["queue"]), "resources " + fields(data["resources"])]
    if not data["capacity_valid"]:
        lines.append("Invalid desktop capacity. Check MAX_DESKTOPS.")
    lines += [f"desktop {i} " + fields(row) for i, row in enumerate(data["desktops"], 1)]
    recent = data["recent_failures"]
    lines.append(f'failed_units={data["failed_units"]} recent_failures=' +
                 ("unavailable" if recent is None else str(len(recent))))
    lines += ["failure " + fields(row) for row in recent or ()]
    return "\n".join(lines)


def main():
    parser = Parser(prog="agent-desktop monitor", description=__doc__, allow_abbrev=False)
    options(parser)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--watch", type=int, choices=range(1, 3601), metavar="SECONDS")
    args = parser.parse_args()
    while True:
        data = remote(args) if args.ssh else snapshot()
        print(json.dumps(data, sort_keys=True) if args.json else render(data), flush=True)
        if args.watch is None:
            return int(not data["ok"])
        time.sleep(args.watch)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)

"""Synthetic counters only. Disappearing and reused TIDs must never subtract another thread's work."""
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import meter
import observe
from meter import Snapshot, TICKS, interval
from report import REQUIRED, MODES, ORIGINAL, HISTORICAL, read_run, stats, validate_snapshot

a = Snapshot(host={"some_us": 5})
b = Snapshot(host={"some_us": 6})
worker = (2, 10, 2, 10, "worker")
a.tasks[worker] = 1_000_000_000, 37
b.tasks[worker] = 1_000_000_500, 40
a.waited[(2, 10, "worker")] = 5
b.waited[(2, 10, "worker")] = 7
a.tasks[(3, 10, 4, 20, "chrome")] = 1_000_000_001, 500
b.tasks[(3, 10, 4, 60, "chrome")] = 1_500_000, 1
diff = interval(a, b, .08, 8)
assert diff["direct_cpu_s"] == 2/TICKS + .0000005
assert diff["app_cpu_s"] == .0015 and diff["cpu_s"] == .08
assert diff["schedules"] == {"worker": 3, "chrome": 1}
assert diff["exited_threads"] == 1 and diff["host_change"] == {"some_us": 1}
assert meter.chrome_kind(["/opt/google/chrome/chrome --type=renderer --foo"]) == "renderer"
assert meter.chrome_kind(["chrome", "--type=gpu-process"]) == "gpu-process"
assert meter.chrome_kind(["chrome", "--type=unknown"]) == "other"
assert meter.chrome_kind(["chrome_crashpad_handler"]) == "crashpad"
assert meter.chrome_kind(["chrome", "--user-data-dir=/tmp/profile"]) == "browser"
print("PASS synthetic scheduling and CPU counter deltas")

# A detached browser helper in the controller cgroup must not be discounted
# as test overhead. The real controller's own Python interpreter is excluded.
entry = [str(meter.DRIVER), "other", None]
data = dict(rows={"7": [1, 2, 4096, 0, {}, {}]}, identities={"7": entry}, slice_peak_bytes=4096)
with (patch.object(meter, "counters", return_value=data),
      patch.object(meter, "memory", return_value={})):
    assert not meter.snapshot([], [])["processes"]
    for kind in ("chrome", "playwright", "launcher", "clipboard", "front"):
        entry[1] = kind
        try:
            meter.snapshot([], [])
        except AssertionError as error:
            assert str(error) == "escaped workload process"
        else:
            raise AssertionError("counted a workload process as controller overhead")
print("PASS escaped desktop helpers cannot disappear into controller overhead")

identity, usage = observe.read_process(str(os.getpid()), meter.DRIVER)
assert identity == (str(meter.DRIVER), "other", None) and usage[2] > 0
try:
    observe.read_process(str(os.getpid()), meter.DRIVER / "unrelated")
except PermissionError:
    pass
else:
    raise AssertionError("accepted process from wrong cgroup")

# A renderer can exit after its PSS was read. The second pass over procfs
# will then see empty argv or a vanished PID. Preserve the observed role,
# cgroup and all its memory. Never turn that renderer into another browser.
group = Path("/sys/fs/cgroup/unit")
exited = dict(data, identities={"7": [str(group), "chrome", "renderer"]})
with (patch.object(meter, "counters", return_value=exited),
      patch.object(meter, "memory", return_value={}),
      patch.object(meter, "role", side_effect=AssertionError("second walk"))):
    result = meter.snapshot(["gone"], [group])
    assert result["breakdown"]["chrome.renderer"]["kib"] == 4096, result["breakdown"]
    assert result["desktops"] == [{"chrome": 4096}]
    exited["identities"].clear()
    try:
        meter.snapshot(["gone"], [group])
    except AssertionError as error:
        assert str(error) == "missing process identity"
    else:
        raise AssertionError("unidentified process was free")
print("PASS departed renderer keeps its observed PSS and identity")

def snapshot(mode, *, handoff=False, omit=None):
    roles = set(REQUIRED)
    if mode != "bare":
        roles.update(("front", "worker"))
    if mode == "chrome":
        roles.update(("playwright", "chrome"))
    if mode == "native":
        roles.add("native")
    if handoff:
        roles.add("handoff")
    roles.discard(omit)
    desktop = dict.fromkeys(roles, 100)
    processes = dict(dict.fromkeys(roles, 1), shared=1, dbus=3)
    if "chrome" in roles:
        processes["chrome"] = 10
    return dict(desktops=[desktop], pss_kib=dict(desktop, shared=100), processes=processes,
                slice_peak_bytes=1024000, pre_idle_peak_bytes=1024000)


# Missing helpers or unassigned PSS must never look like a smaller footprint.
info = snapshot("chrome")
validate_snapshot(info, 1, "chrome")
for broken in [dict(info, processes=dict(info["processes"], worker=0)),
               dict(info, processes=dict(info["processes"], chrome=1)),
               dict(info, desktops=[dict(info["desktops"][0], chrome=0)]),
               snapshot("chrome", omit="a11y"), snapshot("chrome", omit="launcher"),
               snapshot("chrome", omit="playwright"), snapshot("chrome", omit="session"),
               dict(info, pss_kib=dict(info["pss_kib"], front=1))]:
    try:
        validate_snapshot(broken, 1, "chrome")
    except ValueError:
        continue
    raise AssertionError("incomplete process accounting accepted")

# Never publish an unmatched run, or silently discard a failed attempt.
assert stats(range(1, 21))[:3] == (20, 10.5, 19)
rows = []
runner = dict(cores=[0, 1], quota=200000, period=100000)
interval_reading = dict(seconds=8.1, cpu_s=.2, direct_cpu_s=.1)
for i, arm in enumerate("BABA"):
    for mode in MODES:
        for returning in ([False] if mode == "bare" else [False, True]):
            row = dict(arm=arm, revision=ORIGINAL if arm == "A" else "f"*40, repeat=i,
                       success=True, phase="done", count=1, mode=mode, returning=returning,
                       cores=[0, 1], hz=100, idle_s=8, settle_s=6, runner=runner, idle=interval_reading,
                       starts=[dict(cold_ms=1000, activation_ms=500)], stop_ms=[1],
                       service=[dict(events=dict(oom_kill=0), peak_bytes=1024000)], settled=snapshot(mode),
                       teardown_peak_bytes=1024000, elapsed_ms=40800, startup_wall_ms=1000, lifecycle_cpu_s=1.3,
                       start_cpu_s=.5, teardown_cpu_s=.1)
            if mode != "bare":
                row.update(timings=dict(warm_ms=[1]*6, view_ms=[2], windows_ms=[1], ui_ms=[1]),
                           trace=interval_reading, post=snapshot(mode))
            if mode == "native":
                row.update(handoff=snapshot(mode, handoff=True), handoff_idle=interval_reading,
                           handoff_ms=12, release_ms=13)
            rows.append(row)
with TemporaryDirectory() as folder:
    path = Path(folder) / "metrics.jsonl"
    against_main = [dict(r, revision=HISTORICAL) if r["arm"] == "A" else r for r in rows]
    path.write_text("".join(json.dumps(r)+"\n" for r in against_main))
    assert read_run(path, HISTORICAL)[1] == "f"*40
    for control, records in ((ORIGINAL, against_main), (HISTORICAL, [dict(r, lifecycle_cpu_s=0) for r in against_main])):
        path.write_text("".join(json.dumps(r)+"\n" for r in records))
        try:
            read_run(path, control)
        except ValueError:
            continue
        raise AssertionError("wrong comparison or missing lifecycle time accepted")
    swapped = rows.copy()
    swapped[-1], swapped[-2] = swapped[-2], swapped[-1]
    adjacent = [dict(r, arm="ABBA"[r["repeat"]],
                     revision=ORIGINAL if "ABBA"[r["repeat"]] == "A" else "f"*40) for r in rows]
    for example in (rows, swapped, adjacent, rows[:-1], rows+[rows[0]], rows[:-1]+[dict(rows[-1], cores=[1, 2])],
                    [dict(r, runner=dict(runner, quota=400000)) for r in rows],
                    rows[:-1]+[dict(rows[-1], post=snapshot("chrome", omit="launcher"))],
                    rows[:-1]+[dict(rows[-1], idle=dict(interval_reading, seconds=1))],
                    rows[:-1]+[dict(rows[-1], teardown_peak_bytes=None)],
                    rows[:-1]+[dict(rows[-1], lifecycle_cpu_s=.8)],
                    [{k: v for k, v in r.items() if k != "lifecycle_cpu_s"} for r in rows],
                    rows[:-1]+[dict(rows[-1], elapsed_ms=15000)],
                    rows[:-1]+[dict(rows[-1], trace=dict(interval_reading, cpu_s=-.01))],
                    rows[:-1]+[dict(rows[-1], success=False, phase="trace", failures=["TimeoutError"])]):
        path.write_text("".join(json.dumps(row)+"\n" for row in example))
        try:
            with redirect_stderr(StringIO()) as errors:
                read_run(path)
        except ValueError:
            assert example is not rows
            if not example[-1]["success"]:
                assert "TimeoutError" in errors.getvalue()
        else:
            assert example is rows
print("PASS matched report controls")


# Early exit and silent skips must fail even if an earlier check printed PASS.
with TemporaryDirectory() as d:
    example = Path(d) / "e2e.py"
    for count, extra, ok in [(2, "", True), (1, "", False), (3, "", False), (2, "SKIP desktop", False),
                              (2, "  unsupported here", False), (0, "", False)]:
        example.write_text(f"print('PASS fixture-private\\n' * {count}); print({extra!r})")
        child = subprocess.run([sys.executable, Path(__file__).with_name("check.py"), sys.executable, example, d],
                               text=True, capture_output=True, timeout=10)
        assert (child.returncode == 0) == ok
        assert "fixture-private" not in child.stdout + child.stderr
print("PASS incomplete, skipped and unsupported installed checks are rejected")

# A pressured sample must account for swap, real reclaim and every order.
import browser
from browser_report import HIGH, LIMITS, measures, validate
from first_report import LIMIT_MIB


# The first-input tests pass numeric high limits, independent of the trace
# plans. Make sure they still induce pressure and always restore the pool.
with TemporaryDirectory() as root:
    pool = Path(root) / "agent-desktops.slice"
    pool.mkdir()
    high = pool / "memory.high"
    high.write_text("max")
    swap = pool / "memory.swap.max"
    swap.write_text("max")
    changes = []

    def configure(verb, flag, name, *args):
        assert (verb, flag, name) == ("set-property", "--runtime", pool.name)
        for prop in args:
            changes.append(prop)
            setting, value = prop.split("=")
            file = {"MemoryHigh": high, "MemorySwapMax": swap}[setting]
            file.write_text("max" if value == "infinity" else value)

    limit = LIMIT_MIB[2][False] << 20
    with patch.object(browser, "ctl", configure):
        with browser.pressure(pool, limit):
            assert high.read_text() == str(limit) and swap.read_text() == "max"
        assert high.read_text() == "max"
        changes.clear()
        try:
            with patch.object(browser, "counters", return_value={"swap": 0}):
                with browser.pressure(pool, HIGH, no_swap=True):
                    assert changes == ["MemorySwapMax=0", f"MemoryHigh={HIGH}"]
                    raise InterruptedError
        except InterruptedError:
            pass
        assert high.read_text() == swap.read_text() == "max"
print("PASS numeric first-input limits, no-swap ordering and interrupted reset")



def browser_pool():
    row = snapshot("chrome")
    row["desktops"] *= 2
    for key in ("pss_kib", "processes"):
        row[key] = {k: v*2 for k, v in row[key].items()}
    row["breakdown"] = {("chrome.renderer" if k == "chrome" else k):
                        {"Pss_Anon:": v, "Pss_File:": 0, "Pss_Shmem:": 0, "SwapPss:": 0, "kib": v,
                         "count": row["processes"][k], "fds": 10} for k, v in row["pss_kib"].items()}
    row["breakdown"]["chrome.renderer"].update({"Pss_Anon:": 120, "kib": 120, "count": 18})
    row["breakdown"]["chrome.browser"] = dict(row["breakdown"]["chrome.renderer"], count=2,
                                               kib=80, **{"Pss_Anon:": 80})
    return row


def pressured(i, arm):
    before = dict(pgmajfault=12, refault=3, high=0, some_us=0, full_us=0, oom=0, oom_kill=0, swap=0, current=4000)
    after = dict(before, high=4, some_us=5, pgmajfault=14, refault=8)
    return dict(success=True, phase="done", plan="pressure", repeat=i, arm=arm, count=2, returning=False,
                revision=ORIGINAL if arm == "A" else "a"*40, runner=runner, high=HIGH, orders=32,
                steps=16, interval=0, work_ms=[1]*32, starts=[dict(cold_ms=20, tabs_ms=10)]*2, stop_ms=[20]*2,
                trace=interval_reading.copy(), idle=interval_reading, settled=browser_pool(),
                before=before, after=after, start_cpu_s=.5, elapsed_ms=56000, lifecycle_cpu_s=1.3, teardown_cpu_s=.1,
                retained=browser_pool(), quiet=dict(interval_reading, seconds=30), settle_s=6,
                teardown_peak_bytes=5024, disconnect_ms=15,
                service=[dict(events={"oom_kill": 0, "oom": 0}, peak_bytes=4)]*2,
                checkpoints=[dict(snapshot=browser_pool(), memory=after.copy(), step=t, ms=5+20*t)
                             for t in (0, 15)])


rows = [pressured(i, arm) for i, arm in enumerate("ABAB")]
assert validate(rows) == ("pressure", "a"*40)
assert validate([dict(r, revision=HISTORICAL) if r["arm"] == "A" else r for r in rows],
                control=HISTORICAL) == ("pressure", "a"*40)
for plan in ("reclaim", "budget"):
    case = deepcopy(rows)
    for row in case:
        row.update(plan=plan, high=LIMITS[plan])
        for phase in (row["after"], *(p["memory"] for p in row["checkpoints"])):
            phase.update(limit=LIMITS[plan], swap_max=0)
        for snap in (row["settled"], row["retained"], *(p["snapshot"] for p in row["checkpoints"])):
            snap["fronts_in_pool"] = 2 if plan == "budget" else 0
    assert validate(case) == (plan, "a"*40)
    for change in (lambda x: x["after"].update(limit=None),
                   lambda x: x["checkpoints"][0]["memory"].update(swap=128),
                   lambda x: x["after"].update(swap_max=None),
                   lambda x: x["settled"].update(fronts_in_pool=1)):
        bad = deepcopy(case)
        change(bad[0])
        try:
            validate(bad)
        except ValueError:
            continue
        raise AssertionError("unverified memory limit or process placement")
print("PASS no-swap thresholds and actual MCP placement required")

sample = deepcopy(rows[0])
sample.update(host_before=dict(some_us=0, full_us=0), host_after=dict(some_us=1, full_us=0),
              disk_after={}, disk_before={})
sample["settled"]["host"] = dict(available_kib=512)
sample["settled"]["breakdown"]["chrome.renderer"]["SwapPss:"] = 64
for phase in ("idle", "trace", "quiet"):
    sample[phase].update(live_cpu_s=dict(chrome=.1, playwright=.02), schedules={"chrome": 2})
numbers = dict(measures(sample))
assert numbers["settled_pss_swap_mib"] == [numbers["settled_whole_mib"][0] + 64/1024]
assert numbers["settled_chrome_driver_mib"] == [400/1024]
assert numbers["trace_live_playwright_s"] == [.02]
assert numbers["pgmajfault"] == [2] and numbers["refault"] == [5]
assert numbers["lifecycle_cpu_s"] == [1.3]


def missing_browser(r):
    # Preserve totals and process counts. Only the browser itself has gone.
    parts = r["settled"]["breakdown"]
    parts["chrome.other"] = parts.pop("chrome.browser")


def false_pressure(r):
    for sample in r["checkpoints"]:
        sample["memory"] = r["before"].copy()


def impossible_pss(r):
    r["settled"]["breakdown"]["chrome.renderer"].update({"Pss_Anon:": -1, "Pss_File:": 121})


accepted = []
for mutate in [missing_browser, impossible_pss, false_pressure,
               lambda r: r.update(start_cpu_s=0), lambda r: r["trace"].update(seconds=.01),
               lambda r: r["after"].update(swap=-1),
               lambda r: r["checkpoints"][-1]["snapshot"]["breakdown"]["worker"].update(fds=0),
               lambda r: r["quiet"].update(seconds=2), lambda r: r["retained"]["pss_kib"].update(front=0),
               lambda r: r.update(elapsed_ms=24), lambda r: r.update(lifecycle_cpu_s=.9),
               lambda r: r.update(orders=31), lambda r: r["work_ms"].pop(), lambda r: r["checkpoints"].pop(),
               lambda r: r["after"].update(some_us=0), lambda r: r["after"].update(high=0),
               lambda r: r["after"].update(oom=1), lambda r: r.update(high=HIGH*2),
               lambda r: r["settled"]["breakdown"]["worker"].update(kib=1),
               lambda r: r["settled"]["breakdown"]["chrome.renderer"].pop("SwapPss:")]:
    example = deepcopy(rows)
    mutate(example[0])
    try:
        validate(example)
    except (KeyError, ValueError):
        continue
    accepted.append(mutate.__code__.co_firstlineno)
assert not accepted, f"accepted broken trials on lines {accepted}"
print("PASS incomplete browser work, fake pressure and missing memory counters rejected")


# Success must mean exactly one trusted insertion on the right foreground field.
import first_report as first

starts = [dict(revision=ORIGINAL if arm == 'A' else 'f'*40, runner=runner, plan="first-pressure",
               arm=arm, repeat=i, competing=other, count=n, returning=ret, index=j, ok=True,
               limit_bytes=first.LIMIT_MIB[n][other] << 20, series_cpu_s=1,
               pressure=dict(oom=0, oom_kill=0, some_us=1, high=2),
               down=2, up=2, focus=1, paste=1, beforeinput=1, input=1, cold_ms=7,
               **dict.fromkeys(first.FLAGS, True), **dict.fromkeys(first.STAGES, 1))
          for i, arm in enumerate("BABA") for other in (False, True) for n in (1, 2, 4)
          for ret in (False, True) for j in range(n)]
assert first.validate(starts) == ("first-pressure", "f"*40)
assert first.validate([dict(r, revision=HISTORICAL) if r["arm"] == "A" else r for r in starts],
                      control=HISTORICAL) == ("first-pressure", "f"*40)
for change in [dict(input=0), dict(paste=2), dict(up=1), dict(untouched=False), dict(field=False),
               dict(visible=False), dict(entered=False), dict(exact=False), dict(acknowledged=False),
               dict(beforeinput=0), dict(failed="TimeoutError"), dict(limit_bytes=0), dict(cold_ms=2),
               dict(series_cpu_s=.5), dict(arm="B"), dict(index=2), dict(input=True), dict(entered=1),
               dict(failed="TimeoutError", ok=False, cold_ms=float("nan"))]:
    try:
        first.validate(starts[:-1] + [dict(starts[-1], **change)])
    except ValueError:
        continue
    raise AssertionError(f"accepted bad first input {change}")
first.validate(starts[:-1] + [dict(starts[-1], ok=False, acknowledged=False, input=0, entered=False)])
print("PASS missed, duplicated, misdirected and mistimed first actions rejected")


# An interrupted run can be inventoried, never accepted as a complete
# performance comparison. Omitting an attempt from within a round is invalid.
interrupted = starts[:20] + starts[28:]
assert first.validate(interrupted, interrupted_first="B") == ("first-pressure", "f"*40)
assert first.validate(starts[28:31], interrupted_first="B") == ("first-pressure", None)
for rows, arm in [(interrupted, None), (interrupted, "A"), (interrupted, "?"),
                  (starts[:12]+starts[13:], "B"), (starts[:28]+starts[:5], "B"),
                  (starts[28:29]+starts[:1], "B")]:
    try:
        first.validate(rows, interrupted_first=arm)
    except ValueError:
        continue
    raise AssertionError("invalid or incomplete first-input series accepted")
print("PASS strict first-input comparisons and accounting for interrupted rounds")

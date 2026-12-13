"""Summarize complete, matched runs. Keep each raw run separate until its pairing is verified."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
import math
from pathlib import Path
import re
from statistics import median, stdev
import sys

ORIGINAL = "3850c0fb7bb1e76729d669172952ab87383b0400"
HISTORICAL = "7235f46117b46d11222d0162d95fe602c10c90d2"
DIRECT = {"front", "worker", "launcher", "session", "clipboard"}
DISPLAY = ("Xtigervnc", "xfce4-session", "xfwm4", "xfsettingsd", "xfdesktop", "xfce4-panel")
REQUIRED = (*DISPLAY, "session", "launcher", "xfconfd", "a11y", "dbus")
MODES = ("bare", "idle", "native", "chrome")
MIB = 1024 * 1024


def require(value, reason):
    if not value:
        raise ValueError(reason)


def condition(row):
    return row["count"], row["mode"], row["returning"]


def validate_snapshot(snapshot, n, mode, *, handoff=False):
    """A successful sample must actually account for the assigned process trees."""
    pieces = Counter()
    require(len(snapshot["desktops"]) == n, "wrong snapshot size")
    for desktop in snapshot["desktops"]:
        require(all(desktop.get(k, 0) > 0 for k in REQUIRED), "incomplete desktop")
        require(all((desktop.get(k, 0) > 0) == (mode != "bare") for k in ("front", "worker")), "MCP missing")
        require(all((desktop.get(k, 0) > 0) == (mode == "chrome") for k in ("chrome", "playwright")),
                "unexpected browser state")
        require((desktop.get("native", 0) > 0) == (mode == "native"), "unexpected native state")
        require((desktop.get("handoff", 0) > 0) == handoff, "unexpected listener state")
        pieces.update(desktop)
    roles = snapshot["pss_kib"]
    pieces.update(shared=roles["shared"])
    require(pieces == Counter(roles) and all(v > 0 for v in roles.values()), "PSS mismatch")
    processes = snapshot["processes"]
    require(processes.keys() == roles.keys() and all(c > 0 for c in processes.values()), "process/PSS mismatch")
    require(all(processes.get(k, 0) == n for k in (*DISPLAY, "session", "launcher", "xfconfd")),
            "wrong desktop processes")
    require(processes.get("dbus", 0) >= 2*n and processes.get("a11y", 0) >= n, "missing bus")
    expected = n if mode != "bare" else 0
    require(processes.get("worker", 0) == processes.get("front", 0) == expected, "MCP process count")
    if mode == "chrome":
        require(processes.get("chrome", 0) >= n*2 and processes.get("playwright", 0) >= n, "browser children")


def validate_lifecycle(row):
    # These windows do not overlap. Setup, verification, delayed work and cleanup
    # between the windows also count toward the user-slice total.
    samples = [row[k] for k in ("idle", "trace", "handoff_idle", "quiet") if k in row]
    cpu = row["start_cpu_s"] + row["teardown_cpu_s"] + sum(p["cpu_s"] for p in samples)
    total = row.get("lifecycle_cpu_s", -1)
    require(math.isfinite(total) and total + .002 >= cpu, "CPU total omits a phase")
    starts = sum(s["cold_ms"] for s in row["starts"])
    window_ms = 1000*(row["settle_s"]*(1 + int("handoff_idle" in row)) + sum(p["seconds"] for p in samples))
    elapsed = row["elapsed_ms"]
    require(math.isfinite(elapsed) and elapsed + 1 >= starts + sum(row["stop_ms"]) + window_ms,
            "impossible elapsed time")


def read_run(path, control=ORIGINAL):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        rows = [json.loads(line) for line in stream]
    require(rows, "no measurements")
    bad = [r for r in rows if not r["success"] or r.get("phase") != "done"]
    if bad:
        for r in bad:
            print("Failed sample", r["arm"], r["repeat"], condition(r), r.get("phase"),
                  r.get("failures", []), file=sys.stderr)
        raise ValueError(f"{len(bad)} failed samples in {len(rows)} rows")
    plan = rows[0].get("plan", "pair")
    require(plan in ("pair", "compare"), "need a paired run")
    wanted = [(n, mode, returning) for n in ([1, 2, 4] if plan == "compare" else [1])
              for mode in MODES for returning in (False, True)
              if not (plan == "pair" and mode == "bare" and returning)]
    require([(r["repeat"], condition(r)) for r in rows] == [(i, k) for i in range(4) for k in wanted],
            f"incomplete or reordered run with {len(rows)} rows")
    # Only the exact first-round archive predates whole-lifecycle accounting.
    archive = {r["revision"] for r in rows} == {HISTORICAL, "50d9aa8aba7aa702f6b5ce653a6f84c5ca6bdd1e"}
    revisions = {}
    arms = {}
    for row in rows:
        signature = ("cores", "hz", "idle_s", "settle_s", "runner", "plan")
        require(all(row.get(key) == rows[0].get(key) for key in signature), "runner or limits changed")
        require(len(set(row["cores"])) == 2 and row["settle_s"] == 6 and row["idle_s"] == 8,
                "wrong CPU count or observation windows")
        runner = row["runner"]
        require(runner["cores"] == row["cores"] and runner["quota"] == 2 * runner["period"] > 0, "CPU limit")
        n, mode, _ = condition(row)
        arm, index, sha = row["arm"], row["repeat"], row["revision"]
        require(arm in ("A", "B") and re.fullmatch("[a-f0-9]{40}", sha), "invalid revision")
        require(revisions.setdefault(arm, sha) == sha and arms.setdefault(index, arm) == arm, "mixed releases")
        require(len(row["starts"]) == len(row["stop_ms"]) == len(row["settled"]["desktops"])
                == len(row["service"]) == n, "wrong desktop count")
        require(all(not s["events"]["oom_kill"] for s in row["service"]), "OOM kill")
        require(all(s["peak_bytes"] > 0 for s in row["service"]), "missing service peak")
        require((row.get("teardown_peak_bytes") or 0) > 0, "unsupported slice peak reset")
        for label in ("settled", "post", "handoff"):
            if label in row:
                validate_snapshot(row[label], n, mode, handoff=label == "handoff")
                require((row[label].get("slice_peak_bytes") or 0) > 0, "missing slice peak")
                if label != "post":
                    require((row[label].get("pre_idle_peak_bytes") or 0) > 0, "missing startup peak")
        require(row["idle"]["seconds"] >= row["idle_s"], "short idle observation")
        require(all(t["cold_ms"] >= t["activation_ms"] > 0 for t in row["starts"]), "implausible start")
        require(all(t > 0 for t in row["stop_ms"]), "missing stop")
        require(row["start_cpu_s"] > 0 and row["teardown_cpu_s"] > 0, "CPU counters missing")
        if not archive:
            validate_lifecycle(row)
        if mode != "bare":
            require("trace" in row and "post" in row, "incomplete warm trace")
            for read in (["view_ms"] if mode == "idle" else ["windows_ms", "ui_ms", "view_ms"]):
                require(len(row["timings"][read]) == n and min(row["timings"][read]) > 0, "missing read")
            require(len(row["timings"]["warm_ms"]) == n*6 and min(row["timings"]["warm_ms"]) > 0,
                    "invalid trace")
        if mode == "native" and n == 1:
            require("handoff" in row and row["handoff_idle"]["seconds"] >= row["idle_s"]
                    and min(row["handoff_ms"], row["release_ms"]) > 0, "missing takeover trace")
        if mode == "native" and n == 2:
            require("queue" in row and row["queue"]["queue_ms"] >= row["queue"]["before_activation_ms"] > 0,
                    "missing queue trace")
        for label in ("idle", "trace", "handoff_idle"):
            if label in row:
                part = row[label]
                require(part["cpu_s"] >= 0 and part["direct_cpu_s"] >= 0 and part["seconds"] > 0, "bad CPU window")
    require(revisions.get("A") == control and revisions.get("B") != control, "wrong control")
    require("".join(arms[i] for i in range(4)) in ("ABAB", "BABA"), "expected alternating releases")
    return rows, revisions["B"], plan


def values(row):
    out = defaultdict(list)

    def add(name, value):
        require(math.isfinite(value), "non-finite measurement")
        out[name].append(value)

    def memory(snapshot, prefix=""):
        pss = snapshot["pss_kib"]
        process = snapshot["processes"]
        total = sum(pss.values())
        own = sum(pss.get(k, 0) for k in DIRECT)
        add(prefix + "whole_mib", total/1024)
        add(prefix + "direct_mib", own/1024)
        add(prefix + "display_mib", sum(pss.get(k, 0) for k in DISPLAY)/1024)
        add(prefix + "stack_mib", (total-sum(pss.get(k, 0) for k in ("shared", "native", "chrome")))/1024)
        add(prefix + "processes", sum(process.values()))
        add(prefix + "direct_processes", sum(process.get(k, 0) for k in DIRECT))
        for k in (*DISPLAY, "front", "worker", "session", "launcher", "shared", "clipboard", "dbus", "xfconfd",
                  "chrome", "playwright", "native", "handoff", "Thunar", "a11y"):
            add(prefix + k + "_mib", pss.get(k, 0)/1024)
        for k in ("front", "worker", "shared", "playwright", "launcher", "native"):
            add(prefix + k + "_processes", process.get(k, 0))
        add(prefix + "browser_processes", process.get("chrome", 0))
        for d in snapshot["desktops"]:
            add(prefix + "per_desktop_mib", sum(d.values())/1024)
            add(prefix + "direct_per_desktop_mib", sum(d.get(k, 0) for k in DIRECT)/1024)

    for k in ("start_cpu_s", "teardown_cpu_s", "startup_wall_ms", "disconnect_ms", "handoff_ms", "release_ms",
              "lifecycle_cpu_s", "elapsed_ms"):
        if k in row:
            add(k, row[k])
    for k, v in row.get("queue", {}).items():
        add(k, v)
    for timing in row["starts"]:
        for k, v in timing.items():
            add(k, v)
    for k, seq in dict(row.get("timings", {}), stop_ms=row["stop_ms"]).items():
        for value in seq:
            add(k, value)
    for label in ("idle", "trace", "handoff_idle"):
        if label in row:
            part = row[label]
            for key in ("cpu_s", "direct_cpu_s", "direct_live_s", "app_cpu_s", "seconds", "exited_threads"):
                if key in part:
                    add(label + "_" + key, part[key])
            add(label + "_schedules", sum(part["schedules"].values()))
            add(label + "_launcher_schedules", part["schedules"].get("launcher", 0))
            for k, v in part.get("live_cpu_s", {}).items():
                add(label + "_" + k + "_live_s", v)
    peaks = [row.get("teardown_peak_bytes")]
    for label in ("settled", "post", "handoff"):
        if label in row:
            snap = row[label]
            memory(snap, "" if label == "settled" else label + "_")
            peaks.append(snap.get("slice_peak_bytes"))
            if label != "post":
                peaks.append(snap.get("pre_idle_peak_bytes"))
    if "direct_pre_idle_cpu_s" in row["settled"]:
        add("direct_pre_idle_cpu_s", row["settled"]["direct_pre_idle_cpu_s"])
    if all(peak is not None for peak in peaks):
        add("slice_peak_mib", max(peaks)/MIB)
        if "slice_before" in row:
            for key, value in row["slice_before"].items():
                add("slice_before_" + key + "_mib", value/MIB)
            add("slice_peak_growth_mib", (max(peaks)-row["slice_before"]["current"])/MIB)
    for service in row["service"]:
        add("service_peak_mib", service["peak_bytes"]/MIB)
        add("service_cpu_s", service["cpu_us"]/1e6)
        add("memory_high_events", service["events"]["high"])
    add("host_available_mib", row["settled"]["host"]["available_kib"]/1024)
    add("host_swap_growth_mib", (row["host_before"]["swap_free_kib"]-row["host_after"]["swap_free_kib"])/1024)
    for k in ("some_us", "full_us"):
        add("host_psi_" + k, row["host_after"][k]-row["host_before"][k])
    for k in ("running", "after"):
        growth = sum(row["disk_" + k].values())-sum(row["disk_before"].values())
        add("disk_" + k + "_mib", growth/MIB)
    return out


def collect(paths, control=ORIGINAL):
    all_values = defaultdict(lambda: defaultdict(list))
    seen = set()
    signature = None
    for path in paths:
        rows, sha, plan = read_run(path, control)
        identity = rows[0]["host_before"]["available_kib"], rows[0]["starts"][0]["cold_ms"]
        require(identity not in seen, "duplicate run")
        seen.add(identity)
        require(signature in (None, (sha, plan)), "different candidates or test plans")
        signature = sha, plan
        for row in rows:
            for key, series in values(row).items():
                all_values[(*condition(row), key)][row["arm"]].extend(series)
    return signature, all_values


def stats(samples):
    # Use the nearest rank. A p95 below 20 observations is the sample maximum.
    n = len(samples)
    return (n, median(samples), sorted(samples)[math.ceil(.95*n)-1], stdev(samples) if n > 1 else None,
            min(samples), max(samples))


def paired_runs(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--control", choices=(ORIGINAL, HISTORICAL), default=ORIGINAL)
    return parser.parse_args()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+", help="one metrics.jsonl or .jsonl.gz per runner")
    parser.add_argument("--csv", action="store_true", help="all metrics, median, p95, sample SD, min and max")
    parser.add_argument("--metric", action="append", help="limit output to named series")
    parser.add_argument("--control", choices=(ORIGINAL, HISTORICAL), default=ORIGINAL)
    args = parser.parse_args()
    (revision, plan), data = collect(args.runs, args.control)
    if args.metric:
        require(set(args.metric) <= {k[-1] for k in data}, "unsupported or unknown metric")
    print(f"{len(args.runs)} complete {plan} runs, A={args.control}, B={revision}, 0 failed samples", file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.csv:
        writer.writerow(["candidate", "count", "mode", "profile", "metric", "arm",
                         "n", "p50", "p95", "sample_sd", "min", "max"])
    else:
        print("n  mode    profile    measure                          samples  A p50 / p95 / SD       B p50 / p95 / SD")
    for (n, mode, returning, metric), arms in sorted(data.items()):
        if args.metric and metric not in args.metric:
            continue
        if not args.metric and not args.csv and metric not in (
            "cold_ms", "warm_ms", "whole_mib", "direct_mib", "trace_cpu_s", "idle_cpu_s",
            "stop_ms", "queue_ms", "handoff_whole_mib",
        ):
            continue
        profile = "returning" if returning else "fresh"
        result = []
        for arm in ("A", "B"):
            if arm not in arms:
                result.append("unavailable")
                continue
            count, p50, p95, sd, low, high = stats(arms[arm])
            if args.csv:
                writer.writerow([revision, n, mode, profile, metric, arm, count, *[
                    round(x, 8) if x is not None else "" for x in (p50, p95, sd, low, high)]])
            else:
                result.append(" / ".join(f"{v:.5g}" if v is not None else "–" for v in (p50, p95, sd)))
        if not args.csv:
            samples = "/".join(str(len(arms[a])) for a in ("A", "B"))
            print(f"{n}  {mode:7} {profile:10} {metric:32} {samples:8} {result[0]:23} {result[1]}")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, TypeError, OSError) as exc:
        sys.exit(f"Invalid comparison. {exc}")

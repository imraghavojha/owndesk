"""Reject incomplete browser comparisons before computing any summaries."""
import csv
import gzip
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

from report import DIRECT, DISPLAY, ORIGINAL, require, stats, validate_snapshot

# 96 gaps at 20 seconds keep the same live sessions working across a full lease.
HIGH = 840 << 20
NO_SWAP = {"reclaim", "budget"}
LIMITS = {"pressure": HIGH, "reclaim": 920 << 20, "budget": 1000 << 20}
PLANS = {"web": ((4,), 8, 0), "endurance": ((2,), 97, 20), **dict.fromkeys(LIMITS, ((2,), 32, 0))}
QUIET = 30


def check_snapshot(snap, n):
    validate_snapshot(snap, n, "chrome")
    require((snap["slice_peak_bytes"] or 0) > 0, "unsupported peaks")
    totals, counts = {}, {}
    for key, v in snap["breakdown"].items():
        role = key.split(".")[0]
        totals[role] = totals.get(role, 0) + v["kib"]
        counts[role] = counts.get(role, 0) + v["count"]
        require(v["SwapPss:"] >= 0 and v["count"] > 0, "missing swap counters")
        if role in ("front", "worker", "playwright"):
            require(v["fds"] > 0, "missing descriptor count")
        parts = [v[f"Pss_{part}:"] for part in ("Anon", "File", "Shmem")]
        require(min(parts) >= 0 and 0 <= v["kib"] - sum(parts) <= 3*v["count"], "PSS categories")
    require(totals == snap["pss_kib"] and counts == snap["processes"], "inconsistent accounting")
    require(snap["breakdown"]["chrome.browser"]["count"] == counts["playwright"] == n,
            "lost or duplicated browser or driver")
    require(snap["breakdown"]["chrome.renderer"]["count"] >= 3*n, "missing renderers")


def validate(rows):
    require(rows and all(r["success"] and r["phase"] == "done" for r in rows), "failed or empty")
    plan = rows[0]["plan"]
    sizes, steps, period = PLANS[plan]
    order = "AB" if period else "ABAB"
    if rows[0]["arm"] == "B":
        order = order[::-1]
    expected = [(j, arm, n, state) for j, arm in enumerate(order) for n in sizes
                for state in ([False, True] if plan == "web" else [False])]
    require([(r["repeat"], r["arm"], r["count"], r["returning"]) for r in rows] == expected,
            "incomplete or reordered browser trials")
    revisions = {}
    for r in rows:
        n, arm, sha = r["count"], r["arm"], r["revision"]
        require(re.fullmatch(r"[a-f0-9]{40}", sha) and revisions.setdefault(arm, sha) == sha
                and (sha == ORIGINAL) == (arm == "A"), "wrong release")
        runner = r["runner"]
        require(r["plan"] == plan and runner == rows[0]["runner"] and len(set(runner["cores"])) == 2
                and runner["quota"] == 2*runner["period"] > 0, "runner or workload changed")
        require(r["orders"] == n*steps == len(r["work_ms"]) and r["steps"] == steps
                and r["interval"] == period and min(r["work_ms"]) > 0, "missing operations")
        require(len(r["starts"]) == len(r["stop_ms"]) == len(r["service"]) == n
                and all(t["cold_ms"] >= t["tabs_ms"] > 0 for t in r["starts"])
                and min(r["stop_ms"]) > 0, "incomplete lifecycle")
        require(r["settle_s"] == 6 and r["idle"]["seconds"] >= 8 and r["quiet"]["seconds"] >= QUIET,
                "short observation")
        trace_ms = r["trace"]["seconds"] * 1000
        # Sessions start sequentially and each round of orders runs concurrently.
        span = sum(max(r["work_ms"][i:i+n]) for i in range(0, n*steps, n))
        minimum = (sum(s["cold_ms"] for s in r["starts"]) + sum(r["stop_ms"]) + trace_ms +
                   (r["settle_s"] + r["idle"]["seconds"] + r["quiet"]["seconds"])*1000)
        require(trace_ms + 1 >= span and trace_ms >= (steps-1)*period*1000 and r["elapsed_ms"] + 1 >= minimum,
                "impossible elapsed time")
        require(r["start_cpu_s"] > 0 and r["teardown_cpu_s"] > 0 and r["teardown_peak_bytes"] > 0,
                "missing lifecycle cost")
        for phase in ("idle", "trace", "quiet"):
            require(r[phase]["cpu_s"] >= 0 and r[phase]["direct_cpu_s"] >= 0, "invalid CPU")
        delta = {k: r["after"][k] - r["before"][k] for k in ("oom_kill", "oom", "some_us", "high")}
        require(not delta["oom_kill"] and not delta["oom"] and
                all(not s["events"]["oom_kill"] and not s["events"]["oom"] and s["peak_bytes"] > 0
                    for s in r["service"]), "OOM")
        require(r["high"] == LIMITS.get(plan), "different pressure target")
        counters = [r["before"], *(c["memory"] for c in r["checkpoints"]), r["after"]]
        for a, b in zip(counters, counters[1:]):
            require(all(b[k] >= a[k] >= 0 for k in ("high", "some_us", "full_us", "oom", "oom_kill")),
                    "non-monotonic memory counter")
        require(all(v["current"] > 0 and v["swap"] >= 0 for v in counters), "invalid resident or swap count")
        if plan in NO_SWAP:
            require(all(c["swap"] == 0 for c in counters) and
                    all(c["swap_max"] == 0 and c["limit"] == LIMITS[plan] for c in counters[1:]),
                    "no-swap reclaim not enforced")
            for shot in (r["settled"], r["retained"], *(point["snapshot"] for point in r["checkpoints"])):
                require(shot["fronts_in_pool"] == (n if plan == "budget" else 0), "MCP in wrong slice")
        if plan in LIMITS:
            require(all(counters[-2][k] > counters[0][k] for k in ("some_us", "high")),
                    "no reclaim during workload")
        check_snapshot(r["retained"], n)
        check_snapshot(r["settled"], n)
        require(r["settled"]["pre_idle_peak_bytes"] > 0, "missing startup peak")
        require(len(r["cycles"]) == 2 and r["gap"]["seconds"] >= 30 and trace_ms >= 30000+span, "missing age window")
        check_snapshot(r["aged"], n)
        indexes = [0, steps//2-1, steps//2, steps-1] if not period else list(range(0, steps, 12))
        require([c["step"] for c in r["checkpoints"]] == indexes, "lost checkpoints")
        last_ms = 0
        for c in r["checkpoints"]:
            require(last_ms < c["ms"] <= trace_ms + 1 and c["ms"] >= period*c["step"]*1000, "short session")
            last_ms = c["ms"]
            check_snapshot(c["snapshot"], n)
            if period and c["step"] and c["step"] % 24 == 0:
                require(c["queries"] == n and c["before_query_peak"] > 0, "missing settings checks")
                for role in ("front", "worker", "Xtigervnc", "xfce4-session", "xfdesktop", "xfwm4",
                             "xfce4-panel", "xfsettingsd", "launcher", "session", "playwright"):
                    require(c["before_query"][role] == n, "lost desktop process")
        if period:
            # Long-lived FDs must stabilize once all tabs and the first
            # downloads are open. Worker and front are one-per-session.
            for key in ("front", "worker", "playwright"):
                values = [c["snapshot"]["breakdown"][key]["fds"] for c in r["checkpoints"]]
                values.append(r["retained"]["breakdown"][key]["fds"])
                require(min(values) > 0 and max(values) <= values[0] + 2*n, "descriptor growth")
    return plan, revisions["B"]


def measures(r):
    yield "cold_ms", [t["cold_ms"] for t in r["starts"]]
    yield "work_ms", r["work_ms"]
    yield "stop_ms", r["stop_ms"]
    for key in ("start_cpu_s", "disconnect_ms", "orders", "elapsed_ms", "teardown_cpu_s"):
        yield key, [r[key]]
    for phase in ("idle", "trace", "quiet"):
        for k in ("seconds", "cpu_s", "direct_cpu_s"):
            yield phase+"_"+k, [r[phase][k]]
        for role in ("chrome", "playwright"):
            yield phase+"_live_"+role+"_s", [r[phase]["live_cpu_s"][role]]
        yield phase+"_schedules", [sum(r[phase]["schedules"].values())]
    for k in ("high", "some_us", "full_us"):
        yield k, [r["after"][k] - r["before"][k]]
    for k in ("some_us", "full_us"):
        yield "host_psi_" + k, [r["host_after"][k] - r["host_before"][k]]
    yield "host_available_mib", [r["settled"]["host"]["available_kib"]/1024]
    yield "swap_peak_sample_mib", [max(c["memory"]["swap"] for c in r["checkpoints"])/2**20]
    yield "disk_growth_mib", [(sum(r["disk_after"].values())-sum(r["disk_before"].values()))/2**20]
    yield "service_peak_mib", [s["peak_bytes"]/2**20 for s in r["service"]]
    checkpoints = [c["snapshot"] for c in r["checkpoints"]]
    peaks = [r["settled"]["pre_idle_peak_bytes"], r["teardown_peak_bytes"],
             *(s["slice_peak_bytes"] for s in [r["settled"], *checkpoints, r["retained"]]),
             *(c["before_query_peak"] for c in r["checkpoints"] if "before_query_peak" in c)]
    yield "slice_peak_mib", [max(peaks)/2**20]
    for phase, snap in [("settled", r["settled"]), ("first", checkpoints[0]), ("last", checkpoints[-1]),
                        ("retained", r["retained"])]:
        pss, parts = snap["pss_kib"], snap["breakdown"]
        yield phase+"_per_desktop_mib", [sum(d.values())/1024 for d in snap["desktops"]]
        yield phase+"_processes", [sum(snap["processes"].values())]
        yield phase+"_browser_processes", [snap["processes"]["chrome"]]
        yield phase+"_whole_mib", [sum(pss.values())/1024]
        swap = sum(v["SwapPss:"] for v in parts.values())
        yield phase+"_pss_swap_mib", [(sum(pss.values()) + swap)/1024]
        yield phase+"_chrome_driver_mib", [(pss["chrome"] + pss["playwright"])/1024]
        yield phase+"_display_mib", [sum(pss[k] for k in DISPLAY)/1024]
        yield phase+"_direct_mib", [sum(pss.get(k, 0) for k in DIRECT)/1024]
        yield phase+"_renderers", [parts["chrome.renderer"]["count"]]
        for k in ("front", "worker", "chrome", "playwright", "shared"):
            yield phase+"_"+k+"_mib", [pss[k]/1024]
        for k in ("SwapPss", "Pss_Anon", "Pss_File", "Pss_Shmem"):
            yield phase+"_"+k.lower()+"_mib", [sum(v[k+":"] for v in parts.values())/1024]
    yield "growth_mib", [(sum(checkpoints[-1]["pss_kib"].values())-sum(checkpoints[0]["pss_kib"].values()))/1024]


def collect(paths):
    signatures = set()
    seen = set()
    output = {}
    for path in paths:
        with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as file:
            rows = [json.loads(line) for line in file]
        signatures.add(validate(rows))
        require(len(signatures) == 1, "mixed releases or plans")
        identity = rows[0]["starts"][0]["cold_ms"], rows[0]["host_before"]["available_kib"]
        require(identity not in seen, "duplicate VM")
        seen.add(identity)
        for r in rows:
            for name, values in measures(r):
                require(all(math.isfinite(v) for v in values), "invalid measurement")
                group = output.setdefault((r["count"], r["returning"], name), {})
                group.setdefault(identity, {"A": [], "B": []})[r["arm"]].extend(values)
    return signatures.pop(), output


def summary(paths):
    (plan, revision), samples = collect(paths)
    print(f"{len(paths)} complete {plan} runs, A={ORIGINAL}, B={revision}", file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("desktops profile metric n_per_arm baseline_p50 candidate_p50 "
                     "baseline_p95 candidate_p95 baseline_sd candidate_sd median_paired_delta "
                     "vms_lower vms_equal vms_higher").split())
    for (n, returning, name), vms in sorted(samples.items()):
        a, b = [stats([x for pair in vms.values() for x in pair[arm]]) for arm in "AB"]
        require(a[0] == b[0], "unmatched values")
        deltas = [median(p["B"]) - median(p["A"]) for p in vms.values()]
        writer.writerow([n, "returning" if returning else "fresh", name, a[0],
                         *(round(s[i], 7) if s[i] is not None else "" for i in (1, 2, 3) for s in (a, b)),
                         round(median(deltas), 7), sum(d < 0 for d in deltas),
                         sum(d == 0 for d in deltas), sum(d > 0 for d in deltas)])


if __name__ == "__main__":
    summary([Path(p) for p in sys.argv[1:]])

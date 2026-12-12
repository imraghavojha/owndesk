"""Reject incomplete browser comparisons before computing any summaries."""
import csv
import gzip
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

from report import DIRECT, ORIGINAL, require, stats, validate_snapshot

# 96 gaps at 20 seconds keep the same live sessions working across a full lease.
PLANS = {"web": ((1, 2, 4), 4, 0), "pressure": ((2,), 16, 0), "endurance": ((2,), 97, 20)}
HIGH = 840 << 20


def check_snapshot(snap, n):
    validate_snapshot(snap, n, "chrome")
    require((snap["slice_peak_bytes"] or 0) > 0, "unsupported peaks")
    totals, counts = {}, {}
    for key, v in snap["breakdown"].items():
        role = key.split(".")[0]
        totals[role] = totals.get(role, 0) + v["kib"]
        counts[role] = counts.get(role, 0) + v["count"]
        require(v["SwapPss:"] >= 0 and v["count"] > 0, "missing swap counters")
        parts = sum(v[f"Pss_{part}:"] for part in ("Anon", "File", "Shmem"))
        require(0 <= v["kib"] - parts <= 3*v["count"], "PSS categories")
    require(totals == snap["pss_kib"] and counts == snap["processes"], "inconsistent accounting")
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
        require(r["idle"]["seconds"] >= 8 and r["trace"]["seconds"] >= (steps-1)*period,
                "short observation")
        for phase in ("idle", "trace"):
            require(r[phase]["cpu_s"] >= 0 and r[phase]["direct_cpu_s"] >= 0, "invalid CPU")
        delta = {k: r["after"][k] - r["before"][k] for k in ("oom_kill", "oom", "some_us", "high")}
        require(not delta["oom_kill"] and not delta["oom"] and
                all(not s["events"]["oom_kill"] and s["peak_bytes"] > 0 for s in r["service"]), "OOM")
        require(r["high"] == (HIGH if plan == "pressure" else None), "different pressure target")
        if plan == "pressure":
            require(delta["high"] > 0 and delta["some_us"] > 0, "did not exercise reclaim")
        check_snapshot(r["settled"], n)
        require(r["settled"]["pre_idle_peak_bytes"] > 0, "missing startup peak")
        indexes = [0, steps-1] if not period else list(range(0, steps, 12))
        require([c["step"] for c in r["checkpoints"]] == indexes, "lost checkpoints")
        for c in r["checkpoints"]:
            require(c["ms"] >= period * c["step"] * 1000, "short session")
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
                require(min(values) > 0 and max(values) <= values[0] + 2*n, "descriptor growth")
    return plan, revisions["B"]


def measures(r):
    yield "cold_ms", [t["cold_ms"] for t in r["starts"]]
    yield "work_ms", r["work_ms"]
    yield "stop_ms", r["stop_ms"]
    for key in ("start_cpu_s", "disconnect_ms", "orders", "elapsed_ms"):
        yield key, [r[key]]
    for phase in ("idle", "trace"):
        for k in ("seconds", "cpu_s", "direct_cpu_s"):
            yield phase+"_"+k, [r[phase][k]]
    for k in ("high", "some_us", "full_us"):
        yield k, [r["after"][k] - r["before"][k]]
    yield "disk_growth_mib", [(sum(r["disk_after"].values())-sum(r["disk_before"].values()))/2**20]
    yield "service_peak_mib", [s["peak_bytes"]/2**20 for s in r["service"]]
    checkpoints = [c["snapshot"] for c in r["checkpoints"]]
    for phase, snap in [("settled", r["settled"]), ("first", checkpoints[0]), ("last", checkpoints[-1])]:
        pss, parts = snap["pss_kib"], snap["breakdown"]
        yield phase+"_whole_mib", [sum(pss.values())/1024]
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

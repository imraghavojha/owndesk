#!/usr/bin/env python3
"""Verify the raw archives and regenerate the paired comparison CSVs. Standard library."""
import argparse
from collections import Counter, defaultdict
import csv
import itertools
import json
from math import ceil
from pathlib import Path
import random
import subprocess

from audit import COLD, paired, verify
from collect import RAW, ROOT, read

WIDTHS = (1, 2, 4)
BY_TASK = ("primary", *COLD, "queue", "tools", "return", "idle")


def plan_for(head):
    return json.loads(subprocess.check_output(
        ["git", "show", f"{head}:bench/cloud-paired/plan.json"], cwd=ROOT))


def quantile(observations, p, total=None):
    values = sorted(observations)
    index = ceil((len(values) if total is None else total) * p) - 1
    return round(values[index], 3) if 0 <= index < len(values) else None


def distribution(prefix, values, total=None):
    data = list(values)
    out = {prefix + "_n": len(data)}
    for pc in (50, 95):
        k = prefix + "_p" + str(pc)
        out[k] = quantile(data, pc / 100)
        if total is not None:
            out[k + "_all"] = quantile(data, pc / 100, total)
    return out


def pss(snap):
    return sum(v for k, v in snap["pss_kib"].items() if k != "harness") / 1024


def selected(rows, task, n):
    return [r for r in rows if (not n or r["n"] == n) and
            (r["task"] in COLD if task == "primary" else r["task"] == task)]


def rate_summary(batches):
    good = sum(r["passed"] for r in batches)
    total = sum(r["total"] for r in batches)
    elapsed = sum(r["wall_ms"] for r in batches)
    cpu = sum(r["cpu"]["usage_usec"] for r in batches)
    teardown = sum(r.get("stop_ms", 0) for r in batches)
    turnover = all("stop_ms" in r or r["task"] == "queue" for r in batches)
    return dict(attempts=total, correct=good, failed=total - good, batches=len(batches),
                wall_s=round(elapsed / 1000, 6),
                turnover_s=round((elapsed + teardown) / 1000, 6) if turnover else None,
                cpu_s=round(cpu / 1e6, 4),
                cpu_s_per_correct=round(cpu / 1e6 / good, 4) if good else None,
                busy_cores=round(cpu / 1000 / elapsed, 4),
                tasks_hour=round(good * 3600000 / elapsed, 3),
                with_stop_hour=round(good * 3600000 / (elapsed + teardown), 3) if turnover else None)


def summarize(arm, task, n, batches, trials):
    row = dict(arm=arm, task=task, n=n or "all", **rate_summary(batches))
    verify(len(trials) == row["attempts"], "trial denominator")
    count = len(trials)
    if task in ("idle", "return"):
        row.update(tasks_hour=None, with_stop_hour=None, cpu_s_per_correct=None)
    effect = [t["admit_ms"] + t["input_ms"] for t in trials if "input_ms" in t]
    completed = [t["finish_ms"] for t in trials if t["ok"] and task != "idle"]
    row.update(distribution("input_ms", effect, count))
    row.update(distribution("completion_ms", completed, count))
    row.update(distribution("attempt_ms", (t["finish_ms"] for t in trials)))
    row.update(distribution("admission_ms", (t["admit_ms"] for t in trials)))
    row.update(distribution("connect_ms", (t["connect_ms"] for t in trials if "connect_ms" in t)))
    row.update(distribution("app_ready_ms", (t["ready_ms"] - t["screen_ms"] for t in trials if "ready_ms" in t)))
    row.update(distribution("to_effect_ms", (t["input_ms"] - t["ready_ms"] for t in trials if "input_ms" in t)))
    row.update(distribution("after_effect_ms", (t["elapsed_ms"] - t["input_ms"] for t in trials
                                                if t["ok"] and "input_ms" in t)))
    row.update(distribution("private_ms", (t["screen_ms"] for t in trials if "screen_ms" in t)))
    row.update(distribution("activation_ms", (v for b in batches for v in b.get("activation_ms", []) if v)))
    row.update(distribution("service_ms", (t["elapsed_ms"] for t in trials if t["ok"])))
    row.update(distribution("cpu_ms", (b["cpu"]["usage_usec"] / 1000 for b in batches)))
    row.update(distribution("stop_ms", (b["stop_ms"] for b in batches if "stop_ms" in b)))
    calls = [[c for c in t["calls"] if "." in c["op"]] for t in trials]
    row.update(distribution("calls", (len(c) for c in calls)))
    row.update(distribution("tx_bytes", (sum(c["in_bytes"] for c in t["calls"]) for t in trials)))
    row.update(distribution("rx_bytes", (sum(c.get("out_bytes", 0) for c in t["calls"]) for t in trials)))
    snapped = [b["snapshot"] for b in batches if "snapshot" in b]
    row.update(distribution("pss_mib", map(pss, snapped)))
    idle = [b["idle"] for b in batches if "idle" in b and task in ("idle", "form")]
    row.update(distribution("idle_pss_mib", (pss(obs["snapshot"]) for obs in idle)))
    row.update(distribution("idle_mcpu", (obs["cpu"]["usage_usec"] / obs["ms"] for obs in idle)))
    row["oom_kill"] = sum(b["cpu"]["oom_kill"] for b in batches)
    row["pss_unreadable"] = sum(o["unreadable"] for o in snapped)
    row["pss_vanished"] = sum(o["gone"] for o in snapped)
    row["idle_pss_unreadable"] = sum(obs["snapshot"]["unreadable"] for obs in idle)
    row["idle_pss_vanished"] = sum(obs["snapshot"]["gone"] for obs in idle)
    row["idle_completed_batches"] = sum(b["passed"] == b["total"] for b in batches if "idle" in b)
    row["restart_observed"] = sum(t.get("site", {}).get("remembered") is not None for t in trials)
    row["remembered"] = sum(t.get("site", {}).get("remembered") is True for t in trials)
    return row


def dump(directory, filename, records):
    if not records:
        return
    directory.mkdir(exist_ok=True, parents=True)
    keys = dict.fromkeys(k for row in records for k in row)
    with (directory / filename).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(keys), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def paired_rates(a, b, labels):
    """Resample VMs as clusters. Keep all arms, failed work and overlapping jobs together."""
    n = len(a)
    verify(n == len(b) and [t["seed"] for t in a] == [t["seed"] for t in b], "unmatched effect")
    rng = random.Random(5477)
    result = dict(**labels, vms=n, correct_delta=sum(x["correct"] - y["correct"] for x, y in zip(a, b)))
    samples = [rng.choices(range(n), k=n) for _ in range(5000)] if n >= 4 else []
    for prefix, clock in [("", "wall_s"), ("turnover_", "turnover_s")]:
        if not all(t[clock] for t in a+b):
            continue

        def pooled(series, sample):
            return sum(series[j]["correct"] for j in sample) / sum(series[j][clock] for j in sample)

        def change(sample):
            base = pooled(b, sample)
            return 100 * (pooled(a, sample) / base - 1) if base else None

        estimate = change(range(n))
        sims = [x for sample in samples if (x := change(sample)) is not None]
        result[prefix + "delta_pct"] = round(estimate, 3) if estimate is not None else None
        result[prefix + "low"] = quantile(sims, .025)
        result[prefix + "high"] = quantile(sims, .975)
        result[prefix + "faster_vms"] = sum(x["correct"]/x[clock] > y["correct"]/y[clock] for x, y in zip(a, b))
    return result


def calls_by_stage(arm, trials):
    out = []
    for task in (*COLD, "queue", "tools", "return"):
        starts = selected(trials, task, 0)
        traces = defaultdict(list)
        for trial in starts:
            for c in trial["calls"]:
                traces[c["op"]].append(c)
        for op, calls in sorted(traces.items()):
            out.append(dict(arm=arm, task=task, op=op, failed=sum("error" in c for c in calls),
                            **distribution("ms", (c["ms"] for c in calls)),
                            **distribution("tx_bytes", (c["in_bytes"] for c in calls)),
                            **distribution("rx_bytes", (c["out_bytes"] for c in calls if "out_bytes" in c))))
    return out


def visit_cycle(arm, batches, n):
    """Charge enrollment and both stops to each verified second transaction."""
    phases = {t: selected(batches, t, n) for t in ("return", "visit")}
    enrolled, visited = (rate_summary(phases[t]) for t in phases)
    full = rate_summary(phases["return"] + phases["visit"])
    return dict(arm=arm, n=n or "all", attempts=visited["attempts"], enrolled=enrolled["correct"],
                confirmed=visited["correct"], wall_s=full["wall_s"], turnover_s=full["turnover_s"],
                cpu_s=full["cpu_s"], with_stop_hour=(round(visited["correct"]*3600/full["turnover_s"], 3)
                                                     if full["turnover_s"] else None))


def inventory(arm, batches):
    """Dedicated account processes left running at terminal verification."""
    positions = Counter()
    for b in batches:
        positions[b["seed"]] += 1
        if "snapshot" not in b:
            continue
        s = b["snapshot"]
        counts = s["counts"]
        yield dict(seed=b["seed"], arm=arm, position=positions[b["seed"]], task=b["task"], n=b["n"],
                   passed=b["passed"], submitted=b["total"], wall_ms=b["wall_ms"],
                   stop_ms=b.get("stop_ms"), cpu_ms=b["cpu"]["usage_usec"]/1000,
                   switches_checked=sum(bool(item) for item in b.get("switchers", [])),
                   pss_mib=round(pss(s), 3), **{k: counts.get(k, 0) for k in
                   ("mcp", "worker", "Xtigervnc", "xfce4-session", "xfwm4", "openbox", "playwright", "mousepad")},
                   chrome=sum(v for k,v in counts.items() if k.startswith("chrome.")),
                   unreadable=s["unreadable"], vanished=s["gone"])


def common_endpoints(all_trials, left, right):
    """Speed among identical jobs reaching the endpoint in both arms. Never used for throughput."""
    for task, n in itertools.product(("primary", *COLD, "queue"), (0, *WIDTHS)):
        def index(arm):
            return {(r["seed"], r["task"], r["n"], r["i"]): r
                    for r in selected(all_trials[arm], task, n)}

        a, b = index(left), index(right)
        verify(a.keys() == b.keys(), "different job IDs")
        for metric in ("input", "completion"):
            def reached(data):
                if metric == "completion":
                    return {k: r["finish_ms"] for k,r in data.items() if r["ok"]}
                return {k: r["input_ms"] + r["admit_ms"] for k,r in data.items() if "input_ms" in r}

            x, y = reached(a), reached(b)
            shared = sorted(x.keys() & y.keys())
            yield dict(arm=left, reference=right, task=task, n=n or "all", endpoint=metric, due=len(a),
                       reached=len(x), reference_reached=len(y), matched=len(shared),
                       **distribution("ms", (x[k] for k in shared)),
                       **distribution("reference_ms", (y[k] for k in shared)),
                       median_paired_change_pct=quantile([100*(x[k]/y[k]-1) for k in shared], .5),
                       shorter=sum(x[k] < y[k] for k in shared))


def failure_detail(r):
    out = {k: r.get(k) for k in ("seed", "arm", "event", "task", "n", "i", "error", "finish_ms")}
    calls = r.get("calls", [])
    site = r.get("site", {})
    foreground = r.get("foreground", {})
    out.update(last_op=calls[-1]["op"] if calls and isinstance(calls[-1], dict) else None,
               verified_input="input_ms" in r, editor=foreground.get("editor"), chrome=foreground.get("chrome"),
               correct_tag=foreground.get("ours"), hold=foreground.get("hold"),
               posted=len(site.get("posts", [])), downloads=site.get("downloads"),
               full_copy=any(c["full"] for c in site.get("copies", [])) if "copies" in site else None,
               files_checked=" ".join(r.get("files", {})), probe_error=r.get("probe_error"))
    return out


def analyze(run_dir, output):
    data = list(read(run_dir))
    plan = plan_for(data[0][0]["head"])
    verify(sorted(j["seed"] for _, j, _ in data) == sorted(plan["seeds"]), "missing VM")
    all_b, all_t = defaultdict(list), defaultdict(list)
    failures, hosts, per_vm, probes, clock_flags = [], [], [], [], []
    for m, job, files in sorted(data, key=lambda parts: parts[1]["seed"]):
        arms = paired(m, job, files, plan)
        host = files["host"][0]
        hosts.append(dict(seed=host["seed"], job=job["job"], status=job["status"], order=" ".join(arms),
                          **{k: host[k] for k in ("cpu", "cpus", "kernel", "image", "chrome", "chrome_sha256")}))
        for arm in arms:
            batches = [r for r in files[arm] if r["event"] == "batch"]
            all_b[arm].extend(batches)
            all_t[arm].extend(r for r in files[arm] if r["event"] == "trial")
            for r in files[arm]:
                if "error" in r:
                    failures.append(failure_detail(r))
                if r["event"] == "trial":
                    gap = round(r["finish_ms"] - r["admit_ms"] - r["elapsed_ms"], 3)
                    if abs(gap) >= 2:
                        flag = {k: r[k] for k in ("seed","arm","task","n","i","ok","admit_ms","elapsed_ms","finish_ms")}
                        flag.update(gap_ms=gap, batch_ms=next(b["wall_ms"] for b in batches if
                                   (b["task"], b["n"]) == (r["task"],r["n"])))
                        clock_flags.append(flag)
                if r["event"] == "admission":
                    probes.append({k: r.get(k) for k in
                                   ("seed","arm","ok","queued","release_ms","ready_ms","verified_ms","error")})
            for n in (0, *WIDTHS):
                for task in ("primary", "queue", "tools"):
                    per_vm.append(dict(seed=host["seed"], arm=arm, position=arms.index(arm)+1,
                                       task=task, n=n or "all", **rate_summary(selected(batches, task, n))))
    summary, effects = [], []
    comparisons = [(a,b) for a,b in [("own","t3"), ("opt","own"), ("opt","t3"), ("box","own"), ("box","t3")]
                   if a in all_t and b in all_t]
    for task, n in itertools.product(BY_TASK, (0, *WIDTHS)):
        for arm in sorted(all_t):
            row = summarize(arm, task, n, selected(all_b[arm], task, n), selected(all_t[arm], task, n))
            summary.append(row)
            if task in ("primary", "queue") and not n:
                print(run_dir.name, arm, task, row["correct"], "/", row["attempts"],
                      *(row[k] for k in ("completion_ms_p50", "completion_ms_p95", "tasks_hour")))
        if task in ("primary", "queue", "tools"):
            for a, b in comparisons:
                left, right = [[r for r in per_vm if (r["arm"], r["task"], r["n"]) == (k, task, n or "all")]
                               for k in (a, b)]
                effects.append(paired_rates(left, right, dict(arm=a, reference=b, task=task, n=n or "all")))
    calls = [r for arm in sorted(all_t) for r in calls_by_stage(arm, all_t[arm])]
    sessions = [r for arm in sorted(all_t) for r in inventory(arm, all_b[arm])]
    cycles = [visit_cycle(arm, all_b[arm], n) for arm in sorted(all_t) for n in (0, *WIDTHS)]
    common = [r for a,b in comparisons for r in common_endpoints(all_t, a, b)]
    for label, rows in [("clock-flags", clock_flags), ("common", common), ("calls", calls), ("inventory", sessions), ("visit-cycle", cycles),
                        ("summary", summary), ("per-vm", per_vm), ("effects", effects), ("failures", failures),
                        ("admission", probes), ("hosts", hosts)]:
        dump(output, label + ".csv", rows)
    print("Recorded errors", Counter(r["error"] for r in failures))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", help="paired workflow IDs")
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    for run in args.runs:
        analyze(args.raw / run, args.out / run)

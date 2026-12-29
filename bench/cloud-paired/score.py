"""Paired, per-workload ratios. A pooled win cannot pass a losing workload."""
import argparse
from collections import defaultdict
import json
from math import ceil
from pathlib import Path
from statistics import median

from compare import ALL, ARMS, PRIMARY, load


def paired(left, right):
    """Equal weight per VM. Jobs sharing a VM aren't independent samples."""
    by_host = defaultdict(list)
    for key in left.keys() & right.keys():
        by_host[key[0]].append(left[key] / right[key])
    hosts = [median(values) for values in by_host.values()]
    return median(hosts) if hosts else None


def meets(result, target):
    a, b = (result[arm] for arm in ARMS)
    # Zero observed errors on both sides is parity. Never divide by zero.
    return (not a["stop_errors"] and not b["stop_errors"] and a["errors"] <= .8 * b["errors"]
            and all(result[k] is not None and result[k] <= target for k in ("elapsed", "through_stop"))
            and result["pss"] is not None and result["pss"] < 1)


def summary(rows):
    finish, memory, cpu, full, stats = [], [], [], [], []
    for arm in ARMS:
        selected = [r for r in rows if r["arm"] == arm]
        trials = [r for r in selected if r["event"] == "trial"]
        batches = [r for r in selected if r["event"] == "batch"]
        good = {(r["seed"], r["task"], r["n"], r["i"]): r["finish_ms"] for r in trials if r["ok"]}
        finish.append(good)
        intact, pss, costs = {}, {}, {}
        wall = 0
        for b in batches:
            key = b["seed"], b["task"], b["n"]
            elapsed = b["wall_ms"] + b.get("stop_ms", 0)
            wall += elapsed
            if b["passed"] != b["total"]:
                continue
            intact[key] = elapsed
            costs[key] = b["cpu"]["usage_usec"] + b.get("stop_cpu", {}).get("usage_usec", 0)
            sample = b["snapshot"]
            if not sample["unreadable"] and not sample["gone"]:
                pss[key] = sum(sample["pss_kib"].values())
        full.append(intact)
        memory.append(pss)
        cpu.append(costs)
        kth = ceil(len(trials) * .95)
        times = sorted(good.values())
        stats.append(dict(attempts=len(trials), errors=len(trials) - len(good),
                          p95_ms=times[kth - 1] if len(times) >= kth else None,
                          correct_per_hour=len(good) * 3600000 / wall,
                          stop_errors=sum(bool(r.get("error")) for r in selected if r["event"] == "stop")))
    return dict(zip(ARMS, stats), pairs=len(finish[0].keys() & finish[1].keys()),
                elapsed=paired(*finish), through_stop=paired(*full), cpu=paired(*cpu),
                pss=paired(*memory), pss_pairs=len(memory[0].keys() & memory[1].keys()))


def report(rows):
    for task in ("mix", *ALL):
        tasks = PRIMARY if task == "mix" else (task,)
        for width in (None, 1, 2, 4):
            group = [r for r in rows if r.get("task") in tasks and (not width or r["n"] == width)]
            yield dict(task=task, width=width, **summary(group))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--require", type=float, help="fail unless every width meets this time ratio, e.g. 0.8")
    args = parser.parse_args()
    rows = load(args.archive)
    missed = []
    for result in report(rows):
        print(json.dumps(result, allow_nan=False))
        if args.require is None or result["width"] is None or result["task"] == "mix":
            continue
        if not meets(result, args.require):
            missed.append(f'{result["task"]}/{result["width"]}')
    if missed:
        raise SystemExit("Missed or unmeasured: " + ", ".join(missed))


if __name__ == "__main__":
    main()

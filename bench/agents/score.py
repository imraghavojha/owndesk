#!/usr/bin/env python3
"""Pair by input and concurrency. Reject missing, failed or duplicate runs."""
from collections import defaultdict
import fileinput
import json
import math
from statistics import median


def p95(values):
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def score(rows):
    groups = defaultdict(dict)
    for line in rows:
        row = json.loads(line)
        key = row["task"], row["full"], row["fresh"], row["agents"], row["profile"]
        runs = groups[key]
        seed = row["seed"]
        sessions = row["sessions"]
        if seed in runs or [s["seed"] for s in sessions] != list(range(seed, seed + row["agents"])):
            raise ValueError(f"duplicate or mismatched sessions for {key} seed {seed}")
        for session in sessions:
            calls = session["calls"]
            if len(calls) != 12 or not all(c["ok"] for c in calls):
                raise ValueError(f"incomplete or incorrect replay for {key} seed {session['seed']}")
        runs[seed] = row
    if not groups:
        raise ValueError("no measurements")

    for task, full, fresh, agents in sorted({k[:4] for k in groups}):
        profiles = ["t3os", "shell", "work"]
        base = groups[task, full, fresh, agents, "t3os"]
        for profile in profiles:
            runs = groups[task, full, fresh, agents, profile]
            if not base or base.keys() != runs.keys():
                raise ValueError(f"unpaired {task} {profile} results")
            sessions = [s for r in runs.values() for s in r["sessions"]]
            times = [c["ms"] for s in sessions for c in s["calls"]]
            wall = [r["wall_ms"] for r in runs.values()]
            yield dict(task=task, full=full, fresh=fresh, agents=agents, profile=profile, cohorts=len(wall),
                       verified=len(times), call_ms=median(times), call_p95_ms=p95(times),
                       startup_ms=median(s["startup_ms"] for s in sessions),
                       wall_ms=median(wall), wall_p95_ms=p95(wall),
                       cpu_ms=median(r["cpu_ms"] for r in runs.values()),
                       speedup=median(base[i]["wall_ms"] / runs[i]["wall_ms"] for i in runs))


if __name__ == "__main__":
    for row in score(fileinput.input()):
        print(json.dumps({k: round(v, 3) if isinstance(v, float) else v for k, v in row.items()}))

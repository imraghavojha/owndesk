"""Validate concurrent starts. Count misses separately from times to visible success."""
from collections import defaultdict
import csv
import gzip
import json
import math
import re
import sys

from report import ORIGINAL, paired_runs, require, stats

# Targets for one, two and four simultaneous starts, with and without
# a competing GTK input. MemoryHigh applies to the desktop slice alone.
LIMIT_MIB = {1: (440, 460), 2: (740, 790), 4: (1330, 1450)}
STAGES = "probe_ms attach_ms browser_ms navigation_ms focus_ms paste_ms visible_ms".split()
FLAGS = "acknowledged untouched window page field exact entered visible".split()


def correct(r):
    return (all(r[k] is True for k in FLAGS)
            and r["paste"] == r["beforeinput"] == r["input"] == 1
            and r["down"] == r["up"] == 2)


def validate(rows, *, control=ORIGINAL, interrupted_first=None):
    require(rows, "no starts")
    plan, runner = rows[0]["plan"], rows[0]["runner"]
    require(plan in ("first", "first-pressure") and len(set(runner["cores"])) == 2
            and runner["quota"] == 2 * runner["period"] > 0, "wrong plan or CPU limit")
    first = interrupted_first or rows[0]["arm"]
    require(first in ("A", "B"), "invalid first arm")
    order = "ABAB" if first == "A" else "BABA"
    fields = "repeat arm competing count returning index".split()
    expected = [(i, arm, other, n, returning, j)
                for i, arm in enumerate(order) for other in (False, True)
                for n in LIMIT_MIB for returning in (False, True) for j in range(n)]
    if interrupted_first:
        # inside.sh attempts the next arm even if one round aborts on
        # teardown. The archive can count a prefix of each failed round.
        partial = []
        for round_id in range(len(order)):
            count = sum(r["repeat"] == round_id for r in rows)
            partial.extend([step for step in expected if step[0] == round_id][:count])
        expected = partial
    require([tuple(r[k] for k in fields) for r in rows] == expected, "missing or reordered starts")
    revisions = {}
    for r in rows:
        arm, n, rev = r["arm"], r["count"], r["revision"]
        require(r["runner"] == runner and r["plan"] == plan, "configuration changed")
        require(re.fullmatch("[a-f0-9]{40}", rev) and revisions.setdefault(arm, rev) == rev
                and (arm == "A") == (rev == control), "wrong release")
        high = LIMIT_MIB[n][r["competing"]] << 20 if plan == "first-pressure" else None
        p, cpu = r["pressure"], r["series_cpu_s"]
        require(r["limit_bytes"] == high and math.isfinite(cpu) and cpu > 0, "wrong resources")
        require(not (p["oom"] or p["oom_kill"]) and min(p["some_us"], p["high"]) >= 0, "invalid pressure")
        if high:
            require(min(p["high"], p["some_us"]) > 0, "no pressure")
        if not r["index"]:
            series = p, cpu
        require(series == (p, cpu), "inconsistent simultaneous counters")
        if "cold_ms" in r:
            require(math.isfinite(r["cold_ms"]) and r["cold_ms"] > 0, "bad attempt time")
        if "failed" in r:
            require(r["ok"] is False and re.fullmatch("[A-Za-z0-9_]+", r["failed"]), "invalid exception")
            continue
        require(all(type(r[k]) is bool for k in FLAGS) and
                all(type(r[k]) is int and r[k] >= 0 for k in ("down", "up", "paste", "beforeinput", "input")),
                "invalid event counters")
        require(r["ok"] is correct(r), "wrong first-input grade")
        values = [r[k] for k in STAGES]
        require(all(math.isfinite(t) and t >= 0 for t in values)
                and abs(sum(values) - r["cold_ms"]) < .1, "missing startup time")
    return plan, revisions.get("B")


def summary(paths, control=ORIGINAL):
    seen, signatures = set(), set()
    groups = defaultdict(list)
    failures = 0
    for path in paths:
        with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as stream:
            rows = list(map(json.loads, stream))
        signatures.add(validate(rows, control=control))
        key = tuple(r.get("cold_ms") for r in rows)
        require(key not in seen, "duplicate VM")
        seen.add(key)
        for r in rows:
            failures += not r["ok"]
            groups[r["count"], r["competing"], r["returning"], r["arm"]].append(r)
    require(len(signatures) == 1, "missing, mixed or unmatched runs")
    plan, revision = signatures.pop()
    print(f"{len(seen)} {plan} runs, A={control}, B={revision}, {failures} missed", file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("desktops competing profile arm attempts missed metric n p50 p95 sd min max".split())
    for (n, competing, returning, arm), rows in sorted(groups.items()):
        success = [r for r in rows if r["ok"]]
        # Keep failed durations in attempted_ms even if the observation didn't finish.
        series = {"attempted_ms": [r["cold_ms"] for r in rows if "cold_ms" in r],
                  "series_cpu_s": [r["series_cpu_s"] for r in rows if r["index"] == 0],
                  "some_us": [r["pressure"]["some_us"] for r in rows if r["index"] == 0]}
        for metric in ["cold_ms", *STAGES]:
            series[metric] = [r[metric] for r in success]
        for metric, values in series.items():
            writer.writerow([n, int(competing), "returning" if returning else "fresh", arm, len(rows),
                             len(rows) - len(success), metric, len(values),
                             *[round(x, 7) if x is not None else "" for x in
                               (stats(values)[1:] if values else [None]*5)]])
    return failures


if __name__ == "__main__":
    args = paired_runs(__doc__)
    sys.exit(int(bool(summary(args.runs, args.control))))

"""Recompute the paired agent trials. Pass one or more counter files. Times are in seconds."""
import json
from pathlib import Path
from statistics import median
import sys

runs = {}
tasks = []
for path in sys.argv[1:]:
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    group = list(dict.fromkeys(row["task"] for row in rows))
    seeds = sorted({row["seed"] for row in rows})
    assert len(group) == 3 and seeds
    for r in rows:
        key = r["task"], r["seed"], r["arm"]
        assert r["arm"] in ("box", "t3") and key not in runs
        runs[key] = r
    assert len(rows) == len(group) * len(seeds) * 2
    tasks.extend((task, seed) for task in group for seed in seeds)
assert tasks, "Specify web.jsonl, native.jsonl, office.jsonl or all three"
for task in [*dict.fromkeys(t for t, _ in tasks), "all"]:
    pairs = [(runs[t, s, "box"], runs[t, s, "t3"]) for t, s in tasks if task in (t, "all")]
    matches = [(a, b) for a, b in pairs if a["passed"] and b["passed"]]
    print(task, "paired successes", len(matches), "of", len(pairs))
    for arm in zip(*pairs):
        hits = sum(r["passed"] for r in arm)
        total = sum(r["seconds"] for r in arm)
        print(" ", arm[0]["arm"], hits, "correct,", round(total, 2), "seconds,",
              round(3600 * hits / total, 2), "correct/hour,", sum(r["calls"] for r in arm), "calls,",
              sum(r["errors"] for r in arm), "errors")
        if all(r["input_tokens"] is not None for r in arm):
            uncached = sum(r["input_tokens"] - r["cached_input_tokens"] for r in arm)
            print("   tokens", sum(r["input_tokens"] for r in arm), "input,", uncached,
                  "uncached,", sum(r["output_tokens"] for r in arm), "output")
    for metric in ("seconds", "submitted_after_s", "calls"):
        if matches and all(r.get(metric) is not None for pair in matches for r in pair):
            ratios = [a[metric] / b[metric] for a, b in matches]
            medians = [round(median(r[metric] for r in arm), 3) for arm in zip(*matches)]
            print(" ", metric, "medians", *medians, "median paired ratio", round(median(ratios), 3),
                  "OwnDesk wins", sum(r < 1 for r in ratios))


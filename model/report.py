"""Read the per-attempt counters for each arm. Times are seconds."""
import json
from pathlib import Path
from statistics import median
import sys

rows = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
runs = {(r["task"], r["seed"], r["arm"]): r for r in rows}
tasks = ("edit", "unicode", "multi") if "file_bytes" in rows[0] else ("apply", "report", "visual")
seeds = sorted({r["seed"] for r in rows})
assert len(runs) == len(rows) == len(tasks) * len(seeds) * 2
for task in (*tasks, "all"):
    selected = tasks if task == "all" else (task,)
    pairs = [(runs[t, s, "box"], runs[t, s, "t3"]) for t in selected for s in seeds]
    matches = [(a, b) for a, b in pairs if a["passed"] and b["passed"]]
    print(task, "paired successes", len(matches), "of", len(pairs))
    for arm in zip(*pairs):
        hits = sum(r["passed"] for r in arm)
        total = sum(r["seconds"] for r in arm)
        print(" ", arm[0]["arm"], hits, "correct,", round(total, 2), "seconds,",
              round(3600 * hits / total, 2), "correct/hour,", sum(r["calls"] for r in arm), "calls")
        if all(r["input_tokens"] is not None for r in arm):
            uncached = sum(r["input_tokens"] - r["cached_input_tokens"] for r in arm)
            print("   tokens", sum(r["input_tokens"] for r in arm), "input,", uncached,
                  "uncached,", sum(r["output_tokens"] for r in arm), "output")
    for metric in ("seconds", "submitted_after_s", "calls"):
        if matches and metric in rows[0]:
            ratios = [a[metric] / b[metric] for a, b in matches]
            medians = [round(median(r[metric] for r in arm), 3) for arm in zip(*matches)]
            print(" ", metric, "medians", *medians, "median paired ratio", round(median(ratios), 3),
                  "OwnDesk wins", sum(r < 1 for r in ratios))

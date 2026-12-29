"""Use the project grader at e1d5076 or later. Pass the path to bench/cloud-paired."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, sys.argv[1])
from compare import check_trial

names = {"843902a75": "before", "d3394e0ba": "5 ms", "bf3413552": "no added delay"}
runs = defaultdict(dict)
for line in Path(__file__).with_name("input.jsonl").read_text().splitlines():
    row = json.loads(line)
    group = row["seed"], row["task"], row["n"]
    version = names[row["variant"]]
    key = row["event"], *group, row.get("i")
    assert key not in runs[version] and not row.get("error")
    runs[version][key] = row

expected = set()
for seed in range(79041, 79047):
    for toolkit in ("tk", "gtk"):
        for n in (1, 2, 4):
            for event in ("trial", "stop", "plan", "batch"):
                for i in range(n) if event in ("trial", "stop") else [None]:
                    expected.add((event, seed, toolkit, n, i))
for version in names.values():
    rows = runs[version]
    assert rows.keys() == expected
    for key, row in rows.items():
        if key[0] == "trial":
            assert row["ok"]
            check_trial(row)
        if key[0] == "batch":
            assert row["passed"] == row["n"] == row["total"]


def sentence(row):
    return [c["ms"] for c in row["calls"] if c["op"] == "python.submit"][1]


def report(name, event, measure):
    print(name, "in ms")
    for version in names.values():
        pairs = [(measure(base), measure(runs[version][key])) for key, base in runs["before"].items()
                 if key[0] == event]
        print(" ", version, "median", round(median(b for a, b in pairs), 1),
              "paired ratio", round(median(b / a for a, b in pairs), 3),
              "faster", sum(a > b for a, b in pairs), "of", len(pairs))


report("Screen reply", "trial", lambda r: r["screen_ms"])
report("Sentence input", "trial", sentence)
report("Sentence through visible receipt", "trial", lambda r: r["receipts"][1]["ms"])
report("All actions", "trial", lambda r: r["elapsed_ms"])
report("Batch through cleanup", "batch", lambda r: r["wall_ms"] + r["stop_ms"])
report("Batch CPU with cleanup", "batch", lambda r: (r["cpu"]["usage_usec"] + r["stop_cpu"]["usage_usec"]) / 1000)

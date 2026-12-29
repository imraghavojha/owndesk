"""Check the order, application acknowledgments and screenshot metadata."""
import json
from pathlib import Path
from statistics import median

arms = ("t3", "legacy", "current")
for name, pause, apps in (("immediate", 0, ("native", "web", "click")), ("settled", 1000, ("web", "click"))):
    rows = [json.loads(line) for line in Path(__file__).with_name(name + ".jsonl").read_text().splitlines()]
    order = [(i, app, arms[(j + i) % 3]) for i in range(9) for app in apps for j in range(3)]
    assert [(r["batch"], r["app"], r["stack"]) for r in rows] == order
    good = {}
    for row in rows:
        assert row.get("settle_ms", 0) == pause
        if not row["correct"]:
            assert row.get("error")
            continue
        values = [str(i) for i in range(1, 13)] if row["app"] == "click" else ["hello42", "café", "open report 12345"]
        assert [item["value"] for item in row["inputs"]] == values
        assert row["png_bytes"] > 0 and row["size"] == ([1440, 900] if row["stack"] == "t3" else [1280, 800])
        good[row["app"], row["stack"], row["batch"]] = row
    for app in apps:
        for arm in arms:
            passed = [good[app, arm, i] for i in range(9) if (app, arm, i) in good]
            pairs = [(r, good[app, "t3", r["batch"]]) for r in passed if (app, "t3", r["batch"]) in good]
            print(name, app, arm, f"{len(passed)}/9", len(pairs), "paired", end=" ")
            if len(pairs) >= 3 and arm != "t3":
                for field in ("completed_ms", "shot_ms"):
                    print(field, round(median(a[field] / b[field] for a, b in pairs), 3), end=" ")
            print()

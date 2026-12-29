"""Verify the launch grades. Print medians and matched candidate/control ratios."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent
poll, watch, direct = "0c666bb73", "9d4841b94", "931554b31"
apps = ("mousepad", "second", "tk", "chrome", "calc", "galculator")


def compare(left, right):
    assert left and left.keys() == right.keys()
    ratios = [right[k] / left[k] for k in left]
    return (round(median(left.values()), 2), round(median(right.values()), 2),
            round(median(ratios), 3), sum(r < 1 for r in ratios), len(ratios))


def file_check(result, i, r):
    saved = result["files"]["saved"]
    text = f"Authorized check {i} for {r}. Tea and coffee.".encode()
    assert saved["expected"] == saved["observed"] == sha256(text).hexdigest()
    assert saved["bytes"] == len(text)


def check(name, rounds, widths, tasks, versions):
    rows = list(map(json.loads, (root / (name + ".jsonl")).read_text().splitlines()))
    entries = {(x["version"], x["kind"], x["width"], x["round"]): x for x in rows}
    schedule = set(product(versions, tasks, widths, range(rounds)))
    assert len(rows) == len(entries) and set(entries) == schedule
    print(name)
    for key, row in entries.items():
        version, kind, width, r = key
        assert [x["i"] for x in row["results"]] == list(range(width))
        assert row["cpu"]["usage_usec"] > 0 and row["wall_ms"] > 0
        for i, result in enumerate(row["results"]):
            if result["ok"]:
                assert result["accepted"]
                assert 0 < result["reply_ms"] <= result["active_ms"] <= result["total_ms"]
                if kind in apps[:2]:
                    file_check(result, i, r)
    for version in versions:
        results = [result for row in rows if row["version"] == version for result in row["results"]]
        print(" ", version, "correct", sum(x["ok"] for x in results), "of", len(results),
              "initial reply included title", sum(x.get("matched", False) for x in results))
    for task in ("all", *tasks):
        series = {v: {} for v in versions}
        for (v, kind, width, r), row in entries.items():
            if task in ("all", kind) and all(x["ok"] for x in row["results"]):
                series[v][kind, width, r] = row
        common = set.intersection(*(set(x) for x in series.values()))
        for v in versions[1:]:
            def pairs(metric):
                def get(row):
                    if metric == "cpu":
                        return row["cpu"]["usage_usec"] / 1000 / row["width"]
                    if metric == "wall_ms":
                        return row["wall_ms"]
                    return median(x[metric] for x in row["results"])
                return compare(*({k: get(series[a][k]) for k in common} for a in (versions[0], v)))
            if common:
                print(" ", task, v, *(pairs(m) for m in ("reply_ms", "active_ms", "wall_ms", "cpu")))


def mapped():
    rows = list(map(json.loads, (root / "map.jsonl").read_text().splitlines()))
    measurements = {(r["arm"], r["delay"], r["i"]): r for r in rows}
    variants = ("base", "watch", "direct")
    assert len(rows) == len(measurements) == 96
    assert set(measurements) == set(product(variants, (0, .105, .22, .46), range(8)))
    assert all(x["ok"] and x["rc"] == 0 and 0 < x["after"] < x["elapsed"] for x in rows)
    print("mapped window")
    for metric in ("elapsed", "cpu", "after"):
        for arm in variants[1:]:
            print(" ", metric, arm,
                  compare(*({(d, i): r[metric] for (v, d, i), r in measurements.items() if v == a}
                            for a in ("base", arm))))


mapped()
check("launch-pilot", 1, (1,), apps, (poll, watch))
check("launch", 8, (1,), apps, (poll, watch))
check("launch-wide", 6, (2, 4), apps[:3], (poll, watch, direct))
check("launch-direct", 10, (1,), apps, (watch, direct))

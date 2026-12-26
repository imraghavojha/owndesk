"""Verify and summarize a complete two-arm run from downloaded or archived records."""
from collections import Counter
import gzip
import json
from math import ceil
from pathlib import Path
import sys

PRIMARY = ("native", "form", "mixed", "unicode", "recovery", "visit")
ALL = PRIMARY + ("idle", "tools", "return", "queue")
ARMS = ("box", "t3")


def p50(numbers):
    values = sorted(numbers)
    return round(values[(len(values)-1)//2]) if values else None


def read(path):
    if path.exists():
        stream = path.open()
    else:
        stream = gzip.open(str(path) + ".gz", "rt")
    with stream:
        return [json.loads(line) for line in stream]


def load(root):
    records = []
    orders = Counter()
    heads = set()
    for folder in sorted(root.glob("paired-*")):
        host = read(folder / "host.jsonl")
        seed = int(folder.name.split("-")[1])
        assert host[0]["seed"] == seed
        heads.add(host[0]["harness"])
        order, = [tuple(r["arms"]) for r in host if r["event"] == "order"]
        assert set(order) == set(ARMS)
        orders[order] += 1
        for arm in ARMS:
            release, = [r["sha"] for r in host if r["event"] == "release" and r["arm"] == arm]
            assert release == (host[0]["harness"] if arm == "box" else "808d72338a3f6459b57f8f6be5b9ac6f38ce233f")
            rows = read(folder / (arm + ".jsonl"))
            assert rows[0]["event"] == "begin" and rows[-1]["event"] == "end"
            assert all(r["seed"] == seed and r["arm"] == arm for r in rows)
            expected = {(task, n) for task in ALL for n in (1, 2, 4)}
            for batch in (r for r in rows if r["event"] == "batch"):
                t, n = batch["task"], batch["n"]
                expected.remove((t, n))
                trials = [r for r in rows if r["event"] == "trial" and r["task"] == t and r["n"] == n]
                total = n * (3 if t == "queue" else 1)
                assert sorted(r["i"] for r in trials) == list(range(total))
                assert total == batch["total"] and sum(r["ok"] for r in trials) == batch["passed"]
                assert batch["wall_ms"] > 0
            assert not expected
            records.extend(rows)
    assert len(heads) == 1 and len(orders) == 2 and len(set(orders.values())) == 1
    return records


def metrics(batches, trials):
    passed = [r for r in trials if r["ok"]]
    count = len(passed)
    wall = sum(b["wall_ms"] for b in batches)
    stop = sum(b.get("stop_ms", 0) for b in batches)
    kth = ceil(.95 * len(trials))
    return dict(ok=count, attempts=len(trials), rate=round(3600000 * count / wall),
                inclusive=round(3600000 * count / (wall + stop)),
                screen=p50(r["screen_ms"] for r in trials if "screen_ms" in r),
                first=p50(r["input_ms"] for r in trials if "input_ms" in r),
                finish=p50(r["finish_ms"] for r in passed),
                p95=round(sorted(r["finish_ms"] for r in passed)[kth-1]) if count >= kth else None,
                stop=p50(b["stop_ms"] for b in batches if "stop_ms" in b),
                cpu=round(sum(b["cpu"]["usage_usec"] for b in batches)/1e6/count, 3) if count else None)


def report(rows):
    for name, tasks, width in [("mix", PRIMARY, None), *(("width"+str(n), PRIMARY, n) for n in (1, 2, 4)),
                               *((t, [t], None) for t in ALL)]:
        pairs = {}
        for arm in ARMS:
            cell = [r for r in rows if r["arm"] == arm and r.get("task") in tasks
                    and (not width or r["n"] == width)]
            trials = [r for r in cell if r["event"] == "trial"]
            batches = [r for r in cell if r["event"] == "batch"]
            pairs[arm] = {(r["seed"], r["task"], r["n"], r["i"]): r["finish_ms"] for r in trials if r["ok"]}
            yield dict(group=name, arm=arm, **metrics(batches, trials))
        mutual = pairs["box"].keys() & pairs["t3"].keys()
        yield dict(group=name, mutual=len(mutual), faster=sum(pairs["box"][k] < pairs["t3"][k] for k in mutual))


if __name__ == "__main__":
    data = load(Path(sys.argv[1]))
    for record in report(data):
        print(json.dumps(record))
    for arm in ARMS:
        print(arm, Counter((r["event"], r.get("task"), r["error"]) for r in data
                           if r["arm"] == arm and r.get("error")), file=sys.stderr)

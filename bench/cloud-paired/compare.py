"""Verify and summarize a complete two-arm run from downloaded or archived records."""
from collections import Counter
import gzip
import json
from math import ceil, isfinite
from pathlib import Path
import re
import sys
from statistics import mean, median

from fields import TOOLKITS, color, receipts
from schedule import order as scheduled_order
from site_fixture import Ticket, digest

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


def check_site(task, ticket, site):
    """Reconstruct the expected HTTP trace from the seed, including its POST bytes."""
    assert not site["wrong_profile"] and not site["untrusted"]
    assert site["downloads"] == int(task in ("form", "tools"))
    assert site["copies"] == ([dict(trusted=True, focused=True, full=True)] if task == "mixed" else [])
    if task == "mixed":
        hits, first, ready, posts = ["copy"], [], ["copy"], []
    elif task in ("form", "tools"):
        hits, first, ready = ["form", "download"], ["form"], ["form", "receipt"]
        posts = [("order", f"item={ticket.item}&qty={ticket.qty}&priority=yes")]
    else:
        hits, first, ready = ["start"], ["start"], ["enrolled", "start"]
        posts = [("join", "member=" + ticket.tag)]
        if task == "visit":
            assert type(site["remembered"]) is bool
            stage = "resume" if site["remembered"] else "identify"
            hits.append("visit")
            first.append(stage)
            ready.extend([stage, "confirmed"])
            member = "" if site["remembered"] else f"member={ticket.tag}&"
            posts.append(("confirm", member + "qty=" + ticket.qty))
    assert site["hits"] == hits and site["first"] == sorted(first) and site["ready"] == sorted(ready)
    assert site["posts"] == [dict(action=action, exact=True, sha256=digest(body.encode())) for action, body in posts]


def check_download(row, ticket):
    result = row["download"]
    assert result["expected"] == result["observed"] == digest(ticket.csv)
    assert result["count"] == row["site"]["downloads"] == 1


def check_trial(row):
    task = row["task"]
    ticket = Ticket(row["seed"], "return" if task == "visit" else task, row["n"], row["i"])
    assert row["tag"] == ticket.tag
    if not row["ok"]:
        assert row.get("error")
        return
    assert not row.get("error")
    assert re.fullmatch(r":1(?:0[1-9]|[1-3][0-9]|40)" if row["arm"] == "t3" else r":[2-9][0-9]", row["display"])
    assert 0 <= row["admit_ms"] and 0 < row["connect_ms"] <= row["screen_ms"]
    if task != "idle":
        assert row["screen_ms"] <= row["ready_ms"] <= row["input_ms"] <= row["elapsed_ms"]
    assert row["screen_ms"] <= row["elapsed_ms"] <= row["finish_ms"] and isfinite(row["finish_ms"])
    assert [call["op"] for call in row["calls"][:3]] == ["initialize", "notifications/initialized", "tools/list"]
    assert len(row["calls"]) >= 4 and all(c["ms"] >= 0 and not c.get("error") for c in row["calls"])
    assert sum(c["ms"] for c in row["calls"]) <= row["elapsed_ms"]
    if task in TOOLKITS:
        history = list(receipts(ticket))
        assert len(row["receipts"]) == len(history)
        assert sum(r["ms"] for r in row["receipts"]) <= row["elapsed_ms"] - row["input_ms"]
        for record, (_, data) in zip(row["receipts"], history):
            assert record["ms"] > 0 and record["observed"] == digest(data)
            assert record["color"] == color(ticket.tag, data)
        ops = [call["op"].split(".")[-1] for call in row["calls"]]
        assert ops.count("pointer") == 1 and ops.count("frame") >= 1 + len(history)
        assert ops.count("submit") == len(history) * (2 if row["arm"] == "t3" else 1)
    files = {}
    if task in ("native", "unicode", "recovery", "queue"):
        draft = ticket.item
        if task == "unicode":
            draft += " Zürich 東京 Δ ₹ 🙂"
            files["decoy"] = "do not change"
        if task == "recovery":
            assert row["editor_exit"]
        files.update(draft=draft, note=draft + "\n" + ticket.qty)
    if task == "mixed":
        files["dispatch"] = ticket.receipt
    for key, text in files.items():
        proof = row["files"][key]
        assert digest(text.encode()) == proof["expected"] == proof["observed"]
    if task in ("form", "tools"):
        check_download(row, ticket)
    if task in ("form", "tools", "return", "visit", "mixed"):
        check_site(task, ticket, row["site"])


def check_admission(rows):
    admission, = [r for r in rows if r["event"] == "admission"]
    assert admission["task"] == "admission" and admission["n"] == 2
    if not admission["ok"]:
        assert admission.get("error")
        return
    assert not admission.get("error") and 0 < admission["ready_ms"] <= admission["verified_ms"]
    if admission["arm"] == "box":
        assert admission["queued"] and 0 < admission["release_ms"] < admission["ready_ms"]
    files = {f"editor{i}": Ticket(admission["seed"], "admission", 2, i).item for i in range(3)}
    files["untouched"] = files["editor1"] + "x"
    for name, text in files.items():
        proof = admission["files"][name]
        assert digest(text.encode()) == proof["expected"] == proof["observed"]
    stops = [r for r in rows if r["event"] == "stop" and r["task"] == "admission"]
    assert sorted(r["i"] for r in stops) == [0, 1, 2]
    assert all(0 < r["ms"] < float("inf") for r in stops)


def load(root):
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions.")
    plan = json.loads((root / "plan.json").read_text())
    t3 = plan.get("t3", "808d72338a3f6459b57f8f6be5b9ac6f38ce233f")
    assert t3 in {"808d72338a3f6459b57f8f6be5b9ac6f38ce233f", "d40d76f0d684dceb67251a382da00bfffab57d78"}
    tasks = ALL + TOOLKITS if plan.get("fields") else ALL
    records = []
    orders = Counter()
    heads = set()
    seeds = set()
    for folder in sorted(p for p in root.glob("paired-*") if p.is_dir()):
        host = read(folder / "host.jsonl")
        seed = int(folder.name.split("-")[1])
        assert host[0]["seed"] == seed and seed not in seeds and host[0]["t3"] == t3
        if "ubuntu" in plan:
            assert host[0]["ubuntu"] == plan["ubuntu"]
        seeds.add(seed)
        assert re.fullmatch("[0-9a-f]{40}", host[0]["harness"])
        if "candidate" in host[0] or "t3" in plan:
            assert host[0]["candidate"] == host[0]["harness"]
        heads.add((host[0]["harness"], host[0]["run"]))
        order, = [tuple(r["arms"]) for r in host if r["event"] == "order"]
        assert sorted(order) == sorted(ARMS)
        assert [r["arm"] for r in host if r["event"] == "release"] == list(order)
        if "t3" in plan:
            assert order == scheduled_order(seed, plan) and host[0]["lifecycle"] == "fresh"
        orders[order] += 1
        for arm in ARMS:
            release, = [r["sha"] for r in host if r["event"] == "release" and r["arm"] == arm]
            assert release == (host[0]["harness"] if arm == "box" else t3)
            rows = read(folder / (arm + ".jsonl"))
            assert rows[0]["event"] == "begin" and rows[-1]["event"] == "end"
            assert rows[0].get("wait_for_paint", False) == plan.get("wait_for_paint", False)
            assert all(r["seed"] == seed and r["arm"] == arm for r in rows)
            limits = rows[0]["limits"]
            assert limits["cpu.max"] == "200000 100000" and int(limits["memory.max"]) == 6 << 30
            assert limits["memory.swap.max"] == "0" and limits["delegated_scope"]
            expected = {(task, n) for task in tasks for n in (1, 2, 4)}
            total_trials = sum(3 * n if task == "queue" else n for task, n in expected)
            assert sum(r["event"] == "trial" for r in rows) == total_trials
            assert sum(bool(r.get("error")) for r in rows) == rows[-1]["failures"]
            for batch in (r for r in rows if r["event"] == "batch"):
                t, n = batch["task"], batch["n"]
                expected.remove((t, n))
                trials = [r for r in rows if r["event"] == "trial" and r["task"] == t and r["n"] == n]
                total = n * (3 if t == "queue" else 1)
                assert sorted(r["i"] for r in trials) == list(range(total))
                assert total == batch["total"] and sum(r["ok"] for r in trials) == batch["passed"]
                assert 0 < batch["wall_ms"] < float("inf") and batch["cpu"]["usage_usec"] > 0
                assert max(r["finish_ms"] for r in trials) <= batch["wall_ms"]
                if t != "queue":
                    assert 0 < batch["stop_ms"] < float("inf")
                    displays = [r["display"] for r in trials if "display" in r]
                    assert len(displays) == len(set(displays))
                stops = [r for r in rows if r["event"] == "stop" and r["task"] == t and r["n"] == n]
                # No desktop is allocated when the prior enrollment failed.
                assert sorted(r["i"] for r in stops) == sorted(
                    r["i"] for r in trials if r.get("error") != "enrollment-failed")
                for stop in stops:
                    assert 0 <= stop["ms"] < float("inf")
                    if "t3" in plan and not stop.get("error"):
                        assert 0 <= stop["disconnect_ms"] <= stop["ms"]
                for row in trials:
                    check_trial(row)
            assert not expected
            if "t3" in plan:
                check_admission(rows)
            records.extend(rows)
    assert len(heads) == 1 and len(orders) == 2 and len(set(orders.values())) == 1
    assert len(seeds) == len(plan["seeds"]) and seeds == set(plan["seeds"])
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


def matched(batches, pairs):
    a, b = (pairs[arm] for arm in ARMS)
    mutual = a.keys() & b.keys()
    deltas = [a[k] - b[k] for k in mutual]
    # A fast successful job can be in a batch that has a long timeout
    # elsewhere. Compare batch rates only on the exact same intact batches.
    x, y = (batches[arm] for arm in ARMS)
    clean = x.keys() & y.keys()
    rates = {}
    for arm in ARMS:
        intact = batches[arm]
        correct = sum(intact[k]["total"] for k in clean)
        wall = sum(intact[k]["wall_ms"] for k in clean)
        rates[arm] = round(3600000 * correct / wall) if wall else None
    return dict(mutual=len(deltas), faster=sum(t < 0 for t in deltas), ties=deltas.count(0),
                delta_ms=round(median(deltas)) if deltas else None, clean_batches=len(clean), clean_rates=rates)


def phase_gaps(trials):
    """Mean paired differences in disjoint intervals, in milliseconds."""
    a, b = (trials[arm] for arm in ARMS)
    mutual = a.keys() & b.keys()
    if not mutual:
        return None

    def phases(r):
        return dict(admission=r["finish_ms"] - r["elapsed_ms"], screen=r["screen_ms"],
                    app=r["ready_ms"] - r["screen_ms"], input=r["input_ms"] - r["ready_ms"],
                    rest=r["elapsed_ms"] - r["input_ms"], total=r["finish_ms"])

    differences = []
    for key in mutual:
        left, right = phases(a[key]), phases(b[key])
        differences.append({name: left[name] - right[name] for name in left})
    return {name: round(mean(d[name] for d in differences), 1) for name in differences[0]}


def workloads(rows):
    seen = {r.get("task") for r in rows}
    return ALL + tuple(t for t in TOOLKITS if t in seen)


def report(rows):
    for name, tasks, width in [("mix", PRIMARY, None), *(("width"+str(n), PRIMARY, n) for n in (1, 2, 4)),
                               *((t, [t], None) for t in workloads(rows))]:
        pairs, intact, passed = {}, {}, {}
        for arm in ARMS:
            cell = [r for r in rows if r["arm"] == arm and r.get("task") in tasks
                    and (not width or r["n"] == width)]
            trials = [r for r in cell if r["event"] == "trial"]
            batches = [r for r in cell if r["event"] == "batch"]
            intact[arm] = {(r["seed"], r["task"], r["n"]): r for r in batches if r["passed"] == r["total"]}
            passed[arm] = {(r["seed"], r["task"], r["n"], r["i"]): r for r in trials if r["ok"]}
            pairs[arm] = {k: r["finish_ms"] for k, r in passed[arm].items()}
            yield dict(group=name, arm=arm, **metrics(batches, trials))
        yield dict(group=name, **matched(intact, pairs),
                   mean_gap_ms=phase_gaps(passed) if name != "idle" else None)


if __name__ == "__main__":
    data = load(Path(sys.argv[1]))
    for record in report(data):
        print(json.dumps(record))
    for arm in ARMS:
        print(arm, Counter((r["event"], r.get("task"), r["error"]) for r in data
                           if r["arm"] == arm and r.get("error")), file=sys.stderr)

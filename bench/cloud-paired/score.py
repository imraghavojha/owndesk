"""Paired, per-workload ratios. A pooled win cannot pass a losing workload."""
import argparse
from collections import defaultdict
import json
from math import ceil
from pathlib import Path
from statistics import median

from compare import ARMS, PRIMARY, check_download, check_site, load, read, workloads
from fields import TOOLKITS
from site_fixture import Ticket, digest


def paired(left, right):
    """Equal weight per VM. Jobs sharing a VM aren't independent samples."""
    by_host = defaultdict(list)
    for key in left.keys() & right.keys():
        by_host[key[0]].append(left[key] / right[key])
    hosts = [median(values) for values in by_host.values()]
    return median(hosts) if hosts else None


def meets(result, target):
    a, b = (result[arm] for arm in ARMS)
    times = {"orders": ("elapsed", "repeat"), "edits": ("elapsed", "repeat"),
             "drag": ("elapsed", "scroll", "drop"),
             "clicks": ("elapsed", "resume", "click", "frame")}.get(result.get("task"), ("elapsed", "through_stop"))
    if result.get("task") in TOOLKITS:
        times += ("screen", "first_frame", "click_to_receipt", "sentence", "unicode")
    # Zero observed errors on both sides is parity. Never divide by zero.
    return (not a["stop_errors"] and not b["stop_errors"] and a["errors"] <= target * b["errors"]
            and all(result.get(k) is not None and 0 < result[k] <= target for k in (*times, "cpu"))
            and result.get("pss") is not None and 0 < result["pss"] < 1
            and result["pss_pairs"] * 2 >= result["hosts"])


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
    return dict(zip(ARMS, stats), hosts=len({r["seed"] for r in rows}), pairs=len(finish[0].keys() & finish[1].keys()),
                elapsed=paired(*finish), through_stop=paired(*full), cpu=paired(*cpu),
                pss=paired(*memory), pss_pairs=len(memory[0].keys() & memory[1].keys()))


def report(rows):
    for task in ("mix", *workloads(rows)):
        tasks = PRIMARY if task == "mix" else (task,)
        for width in (None, 1, 2, 4):
            group = [r for r in rows if r.get("task") in tasks and (not width or r["n"] == width)]
            result = dict(task=task, width=width, **summary(group))
            if task in TOOLKITS:
                phases = defaultdict(lambda: {arm: {} for arm in ARMS})
                for row in group:
                    if row["event"] != "trial" or not row["ok"]:
                        continue
                    key = row["seed"], row["n"], row["i"]
                    first, sentence, unicode = row["receipts"]
                    times = dict(screen=row["screen_ms"], first_frame=row["ready_ms"],
                                 click_to_receipt=row["input_ms"] - row["ready_ms"] + first["ms"],
                                 sentence=sentence["ms"], unicode=unicode["ms"])
                    for name, ms in times.items():
                        phases[name][row["arm"]][key] = ms
                for name, values in phases.items():
                    result[name] = paired(*values.values())
            yield result


def live_times(row):
    """Regrade the downloaded files, trusted events and actual reconnect call."""
    assert row["cpu"]["usage_usec"] > 0 and row["ms"] > 0
    calls = row["calls"]
    assert not any(c.get("error") for c in calls)
    assert sum(c["ms"] for c in calls) <= row["ms"]
    if row["task"] == "orders":
        trials = row["orders"]
        assert len(trials) == 5
        for i, trial in enumerate(trials):
            ticket = Ticket(row["seed"], "orders", 1, i)
            assert trial["tag"] == ticket.tag
            assert 0 < trial["ready_ms"] <= trial["input_ms"] <= trial["ms"]
            check_site("form", ticket, trial["site"])
            check_download(trial, ticket)
        assert sum(t["ms"] for t in trials) <= row["ms"]
        return dict(elapsed=[row["ms"]], repeat=[t["ms"] for t in trials[1:]])
    ops = [c["op"].split(".")[-1] for c in calls]
    if row["task"] == "edits":
        drafts = Ticket(row["seed"], "drafts", 1, 0).drafts()
        times = row["edits"]
        assert len(times) == len(drafts) and min(times) > 0 and sum(times) <= row["ms"]
        assert ops.count("revise") >= len(drafts)
        for i, text in enumerate(drafts):
            proof = row["files"][str(i)]
            assert digest(text.encode()) == proof["expected"] == proof["observed"]
        return dict(elapsed=[row["ms"]], repeat=times[1:])
    if row["task"] == "drag":
        item = Ticket(row["seed"], "drag", 1, 0).item
        assert row["hits"] == ["inbox"] and ops.count("drag") == ops.count("wheel") == 1
        assert row["posts"] == [["shown", True], ["end", True, [[item, True, True, True]]]]
        scroll, drop = row["scroll_ms"], row["drop_ms"]
        assert min(scroll, drop) > 0 and scroll + drop <= row["ms"]
        return dict(elapsed=[row["ms"]], scroll=[scroll], drop=[drop])
    assert row["task"] == "clicks" and row["hits"] == ["targets"]
    assert row["posts"] == [[i, True, True, True, True] for i in range(6)]
    assert ops.count("initialize") == ops.count("private") == 2
    first, last = [i for i, op in enumerate(ops) if op == "initialize"]
    assert first == 0 and ops[:last].count("pointer") == ops[last:].count("pointer") == 3
    clicks = row["clicks"]
    assert len(clicks) == 6 and 0 < row["resume_ms"] <= row["ms"]
    assert all(0 < c["frame_ms"] <= c["ms"] for c in clicks)
    assert sum(c["ms"] for c in clicks) + row["resume_ms"] <= row["ms"]
    return dict(elapsed=[row["ms"]], resume=[row["resume_ms"]], click=[c["ms"] for c in clicks],
                frame=[c["frame_ms"] for c in clicks])


def live_report(root):
    plan = json.loads((root / "plan.json").read_text())
    if not plan.get("live"):
        return
    tasks = ["orders", "drag", "clicks"] if plan.get("gestures") else ["orders", "clicks"]
    if plan.get("edits"):
        tasks.insert(1, "edits")
    for task in tasks:
        result = dict(task=task, width=1, hosts=len(plan["seeds"]))
        samples = []
        for arm in ARMS:
            metrics = defaultdict(dict)
            errors = stops = 0
            for seed in plan["seeds"]:
                records = read(root / f"paired-{seed}" / f"{arm}-live.jsonl")
                assert [r["task"] for r in records] == tasks
                row, = [r for r in records if r["task"] == task]
                assert row["arm"] == arm and row["seed"] == seed
                stops += bool(row.get("stop_error"))
                if row.get("error"):
                    errors += 1
                    continue
                values = live_times(row)
                values["cpu"] = [row["cpu"]["usage_usec"]]
                sample = row["snapshot"]
                if not (sample["unreadable"] or sample["gone"]):
                    values["pss"] = [sum(sample["pss_kib"].values())]
                for name, measurements in values.items():
                    for i, value in enumerate(measurements):
                        assert 0 < value < float("inf")
                        metrics[name][seed, i] = value
            samples.append(metrics)
            result[arm] = dict(attempts=len(plan["seeds"]), errors=errors, stop_errors=stops)
        a, b = samples
        result.update({key: paired(a[key], b[key]) for key in sorted(a.keys() | b.keys())})
        result.update(pairs=len(a["elapsed"].keys() & b["elapsed"].keys()),
                      pss_pairs=len(a["pss"].keys() & b["pss"].keys()))
        yield result


def admission_errors(rows):
    # T3 OS admits a third desktop immediately. OwnDesk must respect its
    # configured cap, so compare correctness and cleanup only.
    return sum(bool(r.get("error")) for r in rows if r.get("task") == "admission")


def smaller_install(host):
    sizes = {r["arm"]: r["bytes"] for r in host if r["event"] == "component"}
    return 0 < sizes.get("box", 0) < sizes.get("t3", 0)


def check_acceptance(folder, release):
    manager, = read(folder / "manager.jsonl")
    assert manager["release"] == release
    for name in ("launcher", "workers", "separate_variables", "timeout_reaped", "recovery", "sibling"):
        assert manager[name] is True, name

    rows = read(folder / "probes.jsonl")
    expected = (("switch", "profiles"), ("temporary", "form"), ("wait-editor", "editor"), ("web", "form"))
    assert len(rows) == len(expected)
    for row, (op, task) in zip(rows, expected):
        assert row["release"] == release and row["openbox"] and row["native_keys"]
        assert 0 < row["screen_ms"] <= row["finish_ms"] <= row["total_ms"]
        assert "python." + op in [call["op"] for call in row["calls"]]
        assert row["task"] == task
        ticket = Ticket(row["seed"], task, 1, 0)
        if task == "form":
            assert row["download"]["count"] == 1
            assert row["download"]["observed"] == digest(ticket.csv)
        elif task == "editor":
            assert row["files"]["draft"]["observed"] == digest(ticket.item.encode())
            assert row["files"]["note"]["observed"] == digest((ticket.item + "\n" + ticket.qty).encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--require", type=float,
                        help="require this time, CPU and error ratio, plus lower memory and install size")
    args = parser.parse_args()
    rows = load(args.archive)
    missed = []
    if args.require is not None:
        if admission_errors(rows):
            missed.append("admission")
        for folder in sorted(p for p in args.archive.glob("paired-*") if p.is_dir()):
            host = read(folder / "host.jsonl")
            if not smaller_install(host):
                missed.append(f"install/{folder.name}")
            release = host[0]["harness"][:7]
            try:
                check_acceptance(folder, release)
            except (AssertionError, FileNotFoundError, ValueError):
                missed.append(f"acceptance/{folder.name}")
    for result in (*report(rows), *live_report(args.archive)):
        print(json.dumps(result, allow_nan=False))
        if args.require is None or result["width"] is None or result["task"] == "mix":
            continue
        if not meets(result, args.require):
            missed.append(f'{result["task"]}/{result["width"]}')
    if missed:
        raise SystemExit("Missed or unmeasured: " + ", ".join(missed))


if __name__ == "__main__":
    main()

"""Verify the paired trials, manager activation and same-release acceptance tests."""
from pathlib import Path
import sys
from statistics import median

from compare import ARMS, PRIMARY, load, read, report
from xps_report import click_checks, order_checks, probes, verify

ROOT = Path(__file__).resolve().parent / "evidence"


def checks(row, release):
    assert row["release"] == release
    for name in ("launcher", "workers", "separate_variables", "timeout_reaped", "recovery", "sibling"):
        assert row[name] is True, name


def sensitivity(data, tasks):
    # Recompute the median after dropping each whole host, never individual
    # trials. This shows dependence on a particular VM, not confidence limits.
    passed = [{(r["seed"], r["task"], r["n"], r["i"]): r["finish_ms"] for r in data
               if r["arm"] == arm and r["event"] == "trial" and r["task"] in tasks and r["ok"]}
              for arm in ARMS]
    a, b = passed
    gaps = {k: a[k] - b[k] for k in a.keys() & b.keys()}
    seeds = sorted({r["seed"] for r in data})
    omitted = [median(v for k, v in gaps.items() if k[0] != seed) for seed in seeds]
    print("matched", "+".join(tasks), sum(v < 0 for v in gaps.values()), "/", len(gaps),
          "median gap", round(median(gaps.values())), "leave-one-VM-out range",
          round(min(omitted)), round(max(omitted)))


def campaign(run, workers):
    root = ROOT / str(run)
    data = load(root)
    folders = sorted(root.glob("paired-*"))
    assert len(folders) == 6
    release = read(folders[0] / "host.jsonl")[0]["harness"][:7]
    print("run", run, "build", release)
    for arm in ARMS:
        arm_rows = [r for r in data if r["arm"] == arm]
        print(arm, "admission", sum(r["ok"] for r in arm_rows if r["event"] == "admission"),
              "OOM kills", sum(r["cpu"]["oom_kill"] for r in arm_rows if r["event"] == "batch"),
              "stop errors", sum(bool(r.get("error")) for r in arm_rows if r["event"] == "stop"))
    print("seed, managed launchers, mixed and queue rates including stop (OwnDesk then T3OS)")
    for folder in folders:
        seed = int(folder.name.split("-")[1])
        rows = [r for r in data if r["seed"] == seed]
        launchers = [d["managed"] for r in rows if r["event"] == "batch" and r["arm"] == "box"
                     for d in r.get("switchers", []) if d is not None]
        skipped = sum(r.get("error") == "enrollment-failed" for r in rows
                      if r["event"] == "trial" and r["arm"] == "box")
        assert len(launchers) == 63 - skipped and any(launchers)
        admission, = [r for r in rows if r["event"] == "admission" and r["arm"] == "box"]
        assert admission["ok"]
        assert probes(read(folder / "probes.jsonl"), release) == 4
        if workers:
            row, = read(folder / "manager.jsonl")
            checks(row, release)
        print(seed, f"{sum(launchers)}/{len(launchers)}",
              *(r["inclusive"] for r in report(rows) if "arm" in r and r["group"] in ("mix", "queue")))
    for tasks in (PRIMARY, ("queue",), tuple(t for t in PRIMARY if t != "unicode"),
                  ("form", "mixed", "visit")):
        sensitivity(data, tasks)
    for label, group in (("mix", PRIMARY), ("queue", ("queue",)),
                         ("excluding-unicode", tuple(t for t in PRIMARY if t != "unicode")),
                         ("browser", ("form", "mixed", "visit"))):
        a, b = [{(r["seed"], r["task"], r["n"]): r for r in data
                 if r["event"] == "batch" and r["arm"] == arm and r["task"] in group
                 and r["passed"] == r["total"]} for arm in ARMS]
        good = a.keys() & b.keys()
        jobs = sum(a[k]["total"] for k in good)
        wall = [sum(arm[k]["wall_ms"] + arm[k].get("stop_ms", 0) for k in good) for arm in (a, b)]
        print("intact", label, len(good), "batches", jobs, "jobs", "correct/h with stop",
              *(round(3600000 * jobs / ms) if ms else None for ms in wall))
    for seed in sorted({r["seed"] for r in data}):
        remaining = [r for r in data if r["seed"] != seed]
        print("omit", seed, "mix and queue correct/h with stop",
              *(r["inclusive"] for r in report(remaining) if "arm" in r and r["group"] in ("mix", "queue")))
    for row in report(data):
        if row["group"] in ("mix", "queue", "idle"):
            print(row)


def laptop(release):
    path = ROOT / ("xps-" + release)
    rows = read(path / "paired.jsonl")
    assert len(rows) == 16
    checks(read(path / "manager.jsonl")[0], release)
    click_checks(path, release)
    assert probes(read(path / "acceptance.jsonl"), release) == 4
    for task in ("editor", "form"):
        arms = []
        for version in ("5a5b7d3", release):
            attempts = [r for r in rows if r["release"] == version and r["task"] == task]
            assert sorted(r["seed"] for r in attempts) == [91, 92, 93, 94]
            times = {}
            for r in attempts:
                if r.get("error"):
                    print("miss", version, task, r["seed"], r["error"])
                    continue
                assert r["native_keys"] and r["openbox"]
                verify(r)
                times[r["seed"]] = r["finish_ms"]
            arms.append(times)
        both = arms[0].keys() & arms[1].keys()
        if both:
            print(task, len(both), "matched median ms", *(round(median(arm[k] for k in both)) for arm in arms),
                  "median paired gap", round(median(arms[1][k] - arms[0][k] for k in both)))


def storage(release):
    rows = read(ROOT / ("xps-" + release) / "storage.jsonl")
    expected = [(n, temp) for n in range(91, 97)
                for temp in ((False, True) if n % 2 else (True, False))]
    assert [(r["seed"], r["temporary"]) for r in rows] == expected
    results = {False: {}, True: {}}
    for r in rows:
        assert r["release"] == release and r["native_keys"] and r["task"] == "form"
        if r.get("error"):
            print("miss", release, r["seed"], r["temporary"], r["error"])
            continue
        assert r["openbox"] and 0 < r["screen_ms"] <= r["ready_ms"] <= r["finish_ms"] <= r["total_ms"]
        assert ("python.temporary" if r["temporary"] else "python.web") in [c["op"] for c in r["calls"]]
        verify(r)
        results[r["temporary"]][r["seed"]] = r
    a, b = results[False], results[True]
    common = a.keys() & b.keys()
    print("profile comparison, persistent then temporary", len(a), len(b), "matched", len(common))
    for field in ("screen_ms", "ready_ms", "finish_ms", "total_ms"):
        if common:
            gaps = [b[k][field] - a[k][field] for k in common]
            print(field, *(round(median(arm[k][field] for k in common)) for arm in (a, b)),
                  "temporary faster", sum(v < 0 for v in gaps), "median paired gap", round(median(gaps)))


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Verification requires Python assertions.")
    campaign(51920219892, False)
    campaign(51920965366, True)
    campaign(51922082175, True)
    laptop("ebb9fbd")
    laptop("1a821ae")
    storage("1a821ae")
    order_checks(ROOT / "xps-1a821ae", "1a821ae")

"""Recompute matched round two records. Inventory aborted and failed runs separately."""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from summarize import MEASURES, report, summarize
from idle import readings
import browser_report
import first_report

ROOT = Path(__file__).resolve().with_name("round2")
CANDIDATE = "e99abd9f8c0c345c74220965e6445e0fdee9ea88"
CONTROLS = {"main": report.HISTORICAL, "optimized": report.ORIGINAL}
MANIFEST = "38892b734f5b89ebd2d3b289cd61c496f9d9bddba92361843f1cd5bac2fc2a46"
COUNTS = dict(compare=96, profile=2, web=24, pressure=4, reclaim=4, budget=4,
              endurance=2, first=112, **{"first-pressure": 112})
EXTRA = """lifecycle_cpu_s elapsed_ms start_io_some_us start_cpu_some_us start_throttled_usec
start_major_faults start_memory_some_us post_front_mib post_worker_mib post_chrome_mib
post_playwright_mib post_direct_mib idle_seconds trace_seconds""".split()
require = report.require


def inventory():
    path = ROOT / "runs.csv"
    require(sha256(path.read_bytes()).hexdigest() == MANIFEST, "inventory changed")
    with path.open() as stream:
        runs = list(csv.DictReader(stream))
    require(runs and len({r["run"] for r in runs}) == len(runs), "missing or duplicate run")
    expected = set()
    for r in runs:
        require(r["control"] in CONTROLS and r["plan"] in COUNTS and re.fullmatch("[0-9]+", r["run"])
                and r["first"] in ("A", "B") and r["ci"] in ("success", "failure", "timed_out", "cancelled"),
                "invalid run")
        if r["sha256"]:
            expected.add(ROOT / r["plan"] / (r["run"] + ".jsonl.gz"))
        else:
            require(r["ci"] != "success", "no evidence for successful run")
    require(set(ROOT.rglob("*.jsonl.gz")) == expected, "missing or extra run files")
    return runs


def check_schedule(runs):
    """Cross-check every planned VM, even if its job produced no measurements."""
    order_pairs = {"compare": 3, "web": 3, "profile": 1, "endurance": 1}
    expected = {(c, p, first): order_pairs.get(p, 2)
                for c in CONTROLS for p in COUNTS for first in ("A", "B")}
    require(Counter((r["control"], r["plan"], r["first"]) for r in runs) == expected,
            "missing planned comparison or unbalanced first releases")
    with (ROOT.parent / "history" / "runs.csv").open() as stream:
        jobs = {row["run"]: row for row in csv.DictReader(stream)
                if row["sha"] == CANDIDATE and row["suite"] in COUNTS}
    require(set(jobs) == {r["run"] for r in runs}, "wrong set of workflows")
    for r in runs:
        job = jobs[r["run"]]
        first = {"original": "A", "candidate": "B"}[job["requested_order"]]
        require((job["suite"], job["result"], job["selected_control"], first) ==
                (r["plan"], r["ci"], CONTROLS[r["control"]], r["first"]), "workflow mismatch")
        require(job["sha256_jsonl"] == r["sha256"], "payload mismatch with workflow inventory")
        if r["ci"] != "success":
            failure = ROOT / "failures" / (r["run"] + "-" + r["plan"] + ".txt")
            require(failure.read_text().startswith("run " + r["run"] + " job "), "missing failure record")


def read(r):
    plan, run, first = r["plan"], r["run"], r["first"]
    control = CONTROLS[r["control"]]
    path = ROOT / plan / (run + ".jsonl.gz")
    if not r["sha256"]:
        return path, []
    data = gzip.decompress(path.read_bytes())
    require(sha256(data).hexdigest() == r["sha256"], "record checksum")
    rows = list(map(json.loads, data.splitlines()))
    require(0 < len(rows) <= COUNTS[plan], "wrong observation count")
    for x in rows:
        if plan == "profile":
            require(x["sha"] in (control[:7], CANDIDATE[:7]), "wrong profile")
            x.update(arm="A" if x["sha"] == control[:7] else "B", success=True)
        else:
            require(x["plan"] == plan and {"A": control, "B": CANDIDATE}[x["arm"]] == x["revision"],
                    "wrong workload or release")
    require(rows[0]["arm"] == first or (r["ci"] != "success" and len(rows) < COUNTS[plan]), "wrong order")
    if plan == "profile":
        require(len(set(x["arm"] for x in rows)) == len(rows), "unmatched profile")
        if len(rows) == 2:
            a, b = (x["costs"] for x in rows)
            require(a["returning"]["saved"] == b["returning"]["saved"], "changed saved configuration")
            for state in ("fresh", "returning"):
                for k in ("settings", "graphics"):
                    require(a[state][k] == b[state][k], "changed graphics or settings")
    if plan.startswith("first"):
        first_report.validate(rows, control=control, interrupted_first=first if r["ci"] != "success" else None)
    return path, rows


def trials(plan, writer=None, *, control="optimized"):
    accepted = []
    seen = set()
    for run in inventory():
        if run["plan"] != plan or run["control"] != control:
            continue
        path, rows = read(run)
        if rows:
            require(run["sha256"] not in seen, "duplicate records")
            seen.add(run["sha256"])
        first = plan.startswith("first")
        key = "ok" if first else "success"
        counts = [sum(x["arm"] == arm for x in rows) for arm in "AB"]
        ok = [sum(x["arm"] == arm and x[key] for x in rows) for arm in "AB"]
        missing = COUNTS[plan] - len(rows)
        failed = [x["arm"] + "-" + x.get("phase", "input") for x in rows if not x[key]]
        complete = not missing and not failed
        require(run["ci"] != "success" or complete, "CI success with missing or failed samples")
        # Include complete input series with misses and report the failed CI
        # result. Keep all incomplete runs out of the timing distributions.
        include = (run["ci"] == "success" or
                   (first and not missing and failed and run["ci"] == "failure"))
        if writer:
            writer.writerow([control, run["run"], plan, run["first"], run["ci"], *counts, *ok, missing,
                             int(bool(include)), " ".join(failed)])
        if run["ci"] != "success":
            print(path.name, run["ci"], "unrun", missing, *failed, file=sys.stderr)
        if include:
            accepted.append(path)
    if not writer:
        require(accepted, "no complete trials")
    return accepted


def profiles(paths):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    header = True
    for path in paths:
        with gzip.open(path, "rt") as f:
            for r in map(json.loads, f):
                for mode in ("native", "chrome"):
                    data, fired = readings(r, mode)
                    if header:
                        writer.writerow(["run", "release", "mode", *data, "reaper"])
                        header = False
                    writer.writerow([path.name.split(".")[0], r["sha"], mode, *data.values(), fired])


def summary(plan, control, paths):
    base = CONTROLS[control]
    if plan == "compare":
        summarize(paths, base, MEASURES + EXTRA)
    elif plan == "profile":
        profiles(paths)
    elif plan in browser_report.PLANS:
        browser_report.summary(paths, base)
    else:
        return first_report.summary(paths, base)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=("attempts", "check", *COUNTS))
    parser.add_argument("--control", choices=CONTROLS, default="optimized")
    args = parser.parse_args()
    if args.plan in ("attempts", "check"):
        from contextlib import redirect_stdout
        from io import StringIO
        checking = args.plan == "check"
        if checking:
            check_schedule(inventory())
        writer = csv.writer(StringIO() if checking else sys.stdout, lineterminator="\n")
        writer.writerow("control run plan first ci A_attempts B_attempts A_ok B_ok unrun included failures".split())
        for name in CONTROLS:
            for case in COUNTS:
                paths = trials(case, writer, control=name)
                if checking and paths:
                    with redirect_stdout(StringIO()):
                        summary(case, name, paths)
                if checking:
                    print(name, case, len(paths), "complete comparisons")
        if checking:
            print("Archive consistency verified. See attempts for failures and incomplete runs.")
    else:
        paths = trials(args.plan, control=args.control)
        return int(bool(summary(args.plan, args.control, paths)))


if __name__ == "__main__":
    sys.exit(main())

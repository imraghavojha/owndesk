#!/usr/bin/env python3
"""Audit and summarize the diagnostic, placement and warm visual evidence."""
import argparse
import base64
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
import re

from analyze import distribution, dump, plan_for, pss, quantile, rate_summary
from audit import RC3, check_host, check_limits, post_digest, saved, verify
from collect import RAW, ROOT, read
from review_site import Board, COUNT
from schedule import cells


def check_episode(row, check_png):
    b = Board(row["seed"], row["n"], row["i"])
    verify(row["tag"] == b.tag and row["ok"] == ("error" not in row), "episode identity")
    site, steps = row["site"], row["steps"]
    for i, step in enumerate(steps):
        verify(i == step["index"] and i < COUNT, "missing step")
        if not step["ok"]:
            verify(i == len(steps) - 1 and not row["ok"], "continued after failure")
            break
        verify(site["posts"][i] == dict(exact=True, sha256=post_digest(b.fields(i))), "order hash")
        verify(site["clicks"][i] == dict(row=i, route=b.route(i)), "wrong button")
        verify(i in site["first"] and i+1 in site["ready"], "step effect")
        verify(step["route"] == b.route(i) and 0 < step["input_ms"] <= step["ms"], "wrong stock")
        x, y = step["buttons"][b.route(i)]
        verify([step["x"], step["y"]] == [x+100, y+31] and step["frames"] > 0, "click target")
        verify((x == step["marker"][0]) == ((b.route(i) == "ship") != b.flipped[i]), "layout")
        verify(step["size"] == ([1440, 900] if row["arm"] == "t3" else [1280, 800]), "geometry")
        if row["n"] == 1 and i == 0:
            png = base64.b64decode(step["widget_png"], validate=True)
            verify(png.startswith(b"\x89PNG\r\n\x1a\n"), "widget crop")
            if check_png:
                from PIL import Image
                from review import locate
                with Image.open(BytesIO(png)) as image:
                    seen = locate(image, i)
                    verify(seen and seen["route"] == b.route(i), "invalid crop")
                    verify(seen["x"] + step["marker"][0] == step["x"] and
                           seen["y"] + step["marker"][1] == step["y"], "crop offset")
    if row["ok"]:
        verify(0 < row["screen_ms"] <= row["input_ms"] < row["finish_ms"] <= 90001, "session budget")
        verify(len(steps) == len(site["posts"]) == len(site["clicks"]) == COUNT and
               site["gets"] == 1 and site["invalid"] == 0 and site["ready"] == list(range(COUNT+1)),
               "bad episode counts")
        ops = Counter(c["op"] for c in row["calls"])
        prefix = "screenshot" if row["arm"] == "t3" else "python"
        click = "click" if row["arm"] == "t3" else "python"
        verify(ops[prefix + ".review"] == sum(s["frames"] for s in steps) and
               ops[click + ".route"] == COUNT, "missing GUI actions")


def review_stats(arm, episodes, groups):
    for n in (0, 1, 2, 4):
        jobs = [r for r in episodes if not n or r["n"] == n]
        batches = [r for r in groups if not n or r["n"] == n]
        success = [r for r in jobs if r["ok"]]
        steps = [s for r in jobs for s in r["steps"]]
        warm = [s["ms"] for s in steps if s["index"] and s["ok"]]
        yield dict(arm=arm, n=n or "all", **rate_summary(batches),
                   orders_due=len(jobs)*COUNT, submitted=sum(len(r["site"]["posts"]) for r in jobs),
                   correct_orders=sum(s["ok"] for s in steps), frames=sum(s["frames"] for s in steps),
                   multi_frame=sum(s["frames"] > 1 for s in steps),
                   **distribution("input_ms", (r["input_ms"] for r in jobs if "input_ms" in r), len(jobs)),
                   **distribution("completion_ms", (r["finish_ms"] for r in success), len(jobs)),
                   **distribution("warm_ms", warm), **distribution("see_ms", (s["see_ms"] for s in steps if s["ok"])),
                   **distribution("pss_mib", (pss(b["snapshot"]) for b in batches)))


def placement(row, seed, arm):
    verify(row["ok"] == ("error" not in row), "placement result")
    if row["ok"]:
        saved(row["files"]["note"], "test")
    return dict(seed=seed, arm=arm, mode=row["mode"], delegated=row["delegated"], scope=row["scope"],
                session=row.get("session"), verified=row["ok"], error=row.get("error"),
                last_op=row["calls"][-1]["op"], cleanup_error=row.get("cleanup_error"))


def trace_result(row):
    steps = row["steps"]
    snap = row.get("settled", {})
    counts = snap.get("counts", {})
    checks = row.get("checks", [])
    if row["ok"]:
        verify(steps == [[True]*4]*7 and len(checks) == 4 and all(c["exact"] for c in checks), "missing keys")
        verify(all(c[-1]["op"] == "python.final-view" and not any("error" in call for call in c)
                   for c in row["calls"]), "missing visual check")
    if row.get("expected_miss"):
        verify(row["fault"] and row["failed_step"] == 1 and "acknowledged input" in steps[-1][0]
               and steps[-1][1:] == [True]*3, "bad fault control")
    zero = checks[0] if checks else {}
    pre = row.get("pre_key", [])
    pre_errors = [c["error"] for c in pre if "error" in c]
    times = [call["ms"] for seq in row["calls"] for call in seq if
             re.fullmatch("python.input[1-6]", call["op"]) and not call.get("error")]
    return dict(seed=row["seed"], arm=row["arm"], cohort=row["cohort"], restart=row["restart"],
                events=row["events"], fault=row.get("fault"), expected_miss=row.get("expected_miss", False),
                ok=row["ok"], error=row.get("error"), failed_step=row.get("failed_step"),
                acknowledged=sum(v is True for step in steps[1:] for v in step),
                attempted=sum(len(s) for s in steps[1:]), fields_exact=sum(c.get("exact", False) for c in checks),
                first_field_exact=zero.get("exact"), first_field_length=zero.get("length"),
                first_visible_pixel=zero.get("pixel"), first_dom_paint=zero.get("paint"),
                first_page_error=zero.get("page_error", False), first_window=zero.get("window"),
                pre_key_attempts=len(pre), pre_key_errors=len(pre_errors), pre_key_error=" ".join(sorted(set(pre_errors))),
                focus_before=sum(c["bench"] for c in pre) if pre and not pre_errors else None,
                processes=sum(counts.values()) - counts.get("harness", 0),
                chrome=sum(v for k,v in counts.items() if k.startswith("chrome.")),
                playwright=counts.get("playwright", 0), pss_mib=round(pss(snap), 3) if snap else None,
                warm_call_p50=quantile(times, .50), warm_call_p95=quantile(times, .95))


def legacy(files):
    verify(files["host"][1] == dict(event="legacy", sha=RC3, exit=0), "historical exit")
    verify([r["sha"] for r in files["profile"]] == ["e34dc63", "3850c0f"], "profile order")
    values = [r["value"] for r in files["host"] if r["event"] == "legacy-log"]
    result = []
    for record in values:
        event = record.split()[1]
        fields = dict(s.split("=") for s in record.split()[2:])
        if event == "chrome":
            verify(fields["count"] == "4", "desktop count")
            result.append(dict(sha=files["profile"][len(result)//4]["sha"], restart=len(result)%4,
                               returning=int(fields["returning"]), passed=False))
        elif event == "settled":
            result[-1].update(pss_mib=round(int(fields["pss_kib"])/1024,3), processes=int(fields["processes"]))
        elif event == "sample-ok":
            result[-1].update(passed=True)
    verify(len(result) == 8 and all(r["passed"] and r["processes"] for r in result), "legacy samples")
    return result


def analyze(run_dir, output, check_png=False):
    jobs = sorted(read(run_dir), key=lambda x: x[1]["seed"])
    plan = plan_for(jobs[0][0]["head"])
    verify([j["seed"] for m,j,f in jobs] == sorted(plan["seeds"]), "missing VM")
    traces, clients, histories, failures = [], [], [], []
    episodes, groups = defaultdict(list), defaultdict(list)
    for m, job, files in jobs:
        seed = job["seed"]
        host = files["host"][0]
        if seed == plan.get("legacy"):
            verify(host["seed"] == seed and host["harness"] == m["head"] and host["run"] == m["run"],
                   "legacy identity")
            histories.extend(legacy(files))
            continue
        arms = check_host(m, job, files, plan)
        for row in files["host"]:
            if row["event"] == "placement":
                clients.append(placement(row, seed, "own"))
        limits = []
        for arm in arms:
            rows = files[arm]
            verify(all(r["seed"] == seed and r["arm"] == arm for r in rows), "row identity")
            if plan["suite"] == "placement":
                verify(sorted(r["mode"] for r in rows) == ["ssh", "ssh-scoped"], "missing placement")
                clients.extend(placement(r, seed, arm) for r in rows)
                limits.extend(r["limits"] for r in rows if r["mode"] == "ssh-scoped")
                continue
            verify(rows[0]["event"] == "begin" and rows[-1]["event"] == "end", "partial arm")
            limits.append(rows[0]["limits"])
            verify(rows[-1]["failures"] == sum("error" in r for r in rows), "lost failure")
            failures.extend({k:r.get(k) for k in ("seed","arm","event","cohort","restart","n","i","error")}
                            for r in rows if "error" in r)
            stops = [r for r in rows if r["event"] == "stop"]
            if plan["suite"] == "review":
                batch = [r for r in rows if r["event"] == "batch"]
                verify([(b["task"], b["n"]) for b in batch] == cells(seed, ("review",)), "review grid")
                for b in batch:
                    n = b["n"]
                    trials = [r for r in rows if r["event"] == "episode" and r["n"] == n]
                    verify(sorted(r["i"] for r in trials) == list(range(n)) and
                           sum(t["ok"] for t in trials) == b["passed"] and
                           sum(s["ok"] for t in trials for s in t["steps"]) == b["orders"] and
                           max(t["finish_ms"] for t in trials) <= b["wall_ms"], "review totals")
                    for t in trials:
                        check_episode(t, check_png)
                    episodes[arm].extend(trials)
                verify(len(stops) == 7, "lost teardown")
                groups[arm].extend(batch)
            else:
                verify(plan["suite"] in ("diagnostic", "forensics"), "unexpected suite")
                trace = [r for r in rows if r["event"] == "trace"]
                verify([(t["cohort"], t["restart"]) for t in trace] ==
                       [(c,i) for c in range(plan["cohorts"]) for i in range(4)], "missing cohort")
                verify(len(stops) == 4 * len(trace), "lost trace teardown")
                for cohort in range(plan["cohorts"]):
                    keys = {tuple(t["tokens"]) for t in trace if t["cohort"] == cohort}
                    verify(len(keys) == 1 and len(set(next(iter(keys)))) == 4, "wrong return profiles")
                traces.extend(trace_result(r) for r in trace)
        check_limits(host, limits)
    stats = [r for arm in sorted(episodes) for r in review_stats(arm, episodes[arm], groups[arm])]
    for name, rows in [("traces", traces), ("legacy", histories), ("placement", clients),
                       ("review", stats), ("failures", failures)]:
        dump(output, name + ".csv", rows)
    for arm in sorted({t["arm"] for t in traces}):
        returning = [t for t in traces if t["arm"] == arm and t["restart"] and not t["fault"]]
        print(run_dir.name, arm, len(returning), "returns", sum(t["ok"] for t in returning), "passed",
              sum(t["acknowledged"] for t in returning), "warm keys acknowledged",
              sum(t["expected_miss"] for t in traces if t["arm"] == arm), "injected misses")
    for r in stats:
        if r["n"] == "all":
            print(run_dir.name, r["arm"], r["correct"], "episodes", r["correct_orders"], "orders",
                  r["tasks_hour"], "episodes/hour", r["warm_ms_p50"], "warm p50 ms")
    if clients:
        print(run_dir.name, "placement", len(clients), "tried", sum(r["verified"] for r in clients), "passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    parser.add_argument("--check-png", action="store_true", help="regrade all widget crops with Pillow")
    args = parser.parse_args()
    for run in args.runs:
        analyze(args.raw / run, args.out / run, args.check_png)

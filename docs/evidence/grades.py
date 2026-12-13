"""Read retained installed checks. Write per-session grades, including failures, to CSV."""
from collections import Counter
import csv
from pathlib import Path
import re
import sys

from round2 import CANDIDATE, CONTROLS, require

ROOT = Path(__file__).resolve().parent
TASKS = "form calculator unicode multi recovery office".split()
SEEDS = {430821: "ABAB", 630118: "BABA"}
MUTATIONS = {"overbook", "take-connected", "accept-stale", "forget-disconnected-human", "reap-batch"}
FAULTS = """focus worker_exit disconnected viewer_timeout delayed_paste launch_locks recording
destination seeding stale routing reaping xcrash calc calc_import calc_saved web-controls tabs
page_cleanup tab_reselection rich_clipboard""".split()


def safe(lines):
    for line in lines:
        if line.startswith("SAFE "):
            _, event, *numbers = line.split()
            values = {}
            for item in numbers:
                key, number = item.split("=")
                require(key not in values and re.fullmatch(r"\d+(\.\d+)?", number), "invalid numeric event")
                values[key] = float(number) if "." in number else int(number)
            yield event, values


def check(lines, suite):
    def all_events(name):
        return [v for k, v in safe(lines) if k == name]

    if suite in ("installed", "extended"):
        for count in (2, 15):
            require(lines.count(f"PASS installed suite, {count} checks, no skips") == 1, "missing installed check")
    if suite in ("extended", "fast"):
        sequences = (100000, 200) if suite == "extended" else (1000, 3)
        for mode, n in zip(["simulation", "CLI differential"], sequences):
            require(any(s.startswith(f"PASS {mode} sequences={n} first_seed=0 ") for s in lines), mode)
        require({l.split()[1] for l in lines if l.startswith("REJECTED ")} == MUTATIONS, "missing mutant")
    if suite in ("isolation", "extended"):
        require([v["inputs"] for v in all_events("grid-ok")] == [4, 8, 16, 32], "incomplete displays")
        require([v["reads"] for v in all_events("browsers-ok")] == [2, 4, 8, 16], "incomplete browsers")
        require(len(all_events("queue-ok")) == 1, "queue")
    if suite in ("soak", "extended"):
        require([x["cycle"] for x in all_events("cycle-ok")] == list(range(12)), "missing restarts")
        require([x["correct"] for x in all_events("first-paste")] == [1]*12, "wrong first paste")
    if suite in ("profiles", "extended"):
        profile, = all_events("profiles-ok")
        require(profile["reads"] == 14 and profile["changed"] == profile["crashed"] == 1, "profile")
        if suite == "profiles":
            require([x["reads"] for x in all_events("retained-login")] == [1, 1], "rollback")
    if suite == "faults":
        require([k[:-3] for k, _ in safe(lines) if k.endswith("-ok")] == FAULTS, "incomplete faults")
        delayed = all_events("delayed-input")
        require(len(delayed) == 7 and all(d["exact"] == d["restored"] == d["entered"] == 1
                                        and d["old"] == 0 for d in delayed), "delayed input")
    if suite == "transfers":
        require([(d["total"], d["correct"]) for d in all_events("copies")] ==
                [(400, 400), (800, 800), (1200, 1200)], "incorrect transfers")


def grades(lines, run, control, writer):
    extended = run["suite"] == "extended"
    seed = int(run["seed"])
    if extended:
        order, rounds = "B", [lines]
    else:
        order = SEEDS[seed]
        require(order[0] == {"original": "A", "candidate": "B"}[run["requested_order"]], "assignment")
        markers = [i for i, s in enumerate(lines) if s.startswith("Graded tasks ")]
        require(len(markers) == 4, "missing task round")
        rounds = [lines[i:j] for i, j in zip(markers, markers[1:] + [len(lines)])]
    problems = 0
    for idx, (arm, lines) in enumerate(zip(order, rounds, strict=True)):
        version = CANDIDATE if arm == "B" else control
        if not extended:
            require(lines[0] == f"Graded tasks {arm}, round {idx}, release {version[:7]}", "release mismatch")
        variants = range(17, 21) if extended else [seed + idx//2]
        starts, stops, totals = [], [], []
        for name, item in safe(lines):
            if name in TASKS:
                starts.append((name, item["seed"]))
            elif name.rpartition("-")[0] in TASKS:
                task, _, grade = name.rpartition("-")
                require(grade in ("failed", "ok"), "unknown grade")
                stops.append((task, grade, item))
            elif name == "graded":
                totals.append(item)
        require(starts == [(t, v) for v in variants for t in TASKS], "missing GUI task")
        total, = totals
        failures = actions = 0
        for (task, variant), (outcome, status, item) in zip(starts, stops, strict=True):
            require(task == outcome and item.get("seed", variant) == variant, "wrong task")
            if status == "failed":
                failures += 1
            else:
                require(min(item[k] for k in ("actions", "calls", "task_ms")) > 0, "empty session")
                actions += item["actions"]
            writer.writerow([run["run"], run["suite"], idx, arm, version, variant, task, status,
                             *[item.get(k, "") for k in ("actions", "calls", "task_ms")]])
        require((failures, actions, len(starts)) == (total["failures"], total["actions"], total["sessions"]),
                "inconsistent grader total")
        problems += failures
    return problems


def main():
    with (ROOT/"history/runs.csv").open() as stream:
        runs = {r["run"]: r for r in csv.DictReader(stream) if r["sha"] == CANDIDATE}
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("run suite round arm release seed task grade actions calls task_ms".split())
    counts = Counter()
    failures = 0
    for path in sorted((ROOT/"checks").glob("*.txt")):
        number, suite = path.stem.split("-", 1)
        run = runs[number]
        lines = path.read_text().splitlines()
        control = run["selected_control"] or CONTROLS["optimized"]
        require(lines[0].startswith(f"run {number} job ") and lines[1] == "Control " + control and
                lines[2].startswith("SHA " + CANDIDATE + " on "), "wrong job or release")
        ok = lines[0].endswith(" success")
        require(ok == (run["result"] == "success"), "unexpected job conclusion")
        if ok:
            check(lines, suite)
        else:
            print(f"Failed installed check {path.name}", file=sys.stderr)
            failures += 1
        if suite in ("tasks", "extended"):
            failures += grades(lines, run, control, writer)
        counts[suite] += 1
    require(counts == dict(fast=2, installed=1, profiles=2, tasks=4, extended=1,
                           isolation=1, soak=1, faults=1, transfers=1), "incomplete check archive")
    print(f"Checked {sum(counts.values())} jobs. See rows for task failures.", file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())

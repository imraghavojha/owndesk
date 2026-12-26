#!/usr/bin/env python3
"""Regrade every archived attempt and compare all derived CSVs byte for byte."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import analyze
from audit import OWN, T3, check_host, check_limits, verify
from collect import RAW, ROOT, read, sha
import supplemental

# The IDs are independent of the current plan. Each archived job uses the
# plan from its own commit, including seed order and candidate fingerprint.
CAMPAIGNS = {
    "51902784732": ("preflight", "7f86080"),
    "51903245389": ("smoke", "a7d32fa"),
    "51903623004": ("pilot", "c4a42fb"),
    "51903835789": ("diagnostic", "2f75ae6"),
    "51904649021": ("baseline", "f23a726"),
    "51904957489": ("forensics", "3abed05"),
    "51905742806": ("rerun", "092e0dc"),
    "51905988085": ("placement", "a2e9878"),
    "51906311372": ("review", "7346d40"),
    "51906434526": ("diagnostic", "184cb1a"),
    "51906806551": ("combined", "c570aae"),
    "51908779387": ("combined", "38160b0"),
}
OPT = "67b666c8de2ba92184d0ef43bc3c90fb1390f3c9"
BOX = "9d218e0f0bc37d7bd7f9b2271c116b308f834033"
SWITCH = "aa977b449ae7e1b24a9d75cc0617f19539c967a8"
CHROME = "4d7a44aee38b1a1aa1f8d52b13b76208c6230098dc9a29b47a65d3f3a9c42998"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def check_patches():
    def product_changes(start, end):
        return git("diff", "--name-only", start, end, "--", ":/", ":(top,exclude)bench/cloud-paired/**",
                   ":(top,exclude).github/workflows/cloud-paired.yml").decode().splitlines()

    verify(product_changes(OWN, OPT) == ["mcp/worker.py"], "unexpected pacing changes")
    verify(product_changes(OPT, BOX) == ["lib/common.sh", "lib/session"], "unexpected session changes")
    verify(git("rev-parse", BOX + ":lib/common.sh").strip() == b"4f2ac208b91b3ee051fc826632471d17355c95b8",
           "common.sh patch")
    verify(git("rev-parse", BOX + ":lib/session").strip() == b"6642c255df8f898e59525a5bb980db978ec6ccd4",
           "session patch")
    verify(product_changes(BOX, SWITCH) == ["lib/session"], "unexpected switcher changes")
    verify(git("rev-parse", SWITCH + ":lib/session").strip() == b"861a8fbaa3ae951c96fe302b7a339cf72c1a5981",
           "switcher patch")
    verify(git("rev-parse", BOX + ":mcp/worker.py") == git("rev-parse", OPT + ":mcp/worker.py"),
           "pacing patch missing")


def component_and_gui():
    base = ROOT / "results"
    for name, default in (("pinned", .1), ("candidate", .04)):
        path = base / "component" / (name + ".jsonl")
        info, *data = map(json.loads, path.read_text().splitlines())
        verify(info["default"] == default and info["package"] == "0.9.54", "wrong component default")
        verify(sorted((r["i"], r["pause"]) for r in data if r["received_once"]) ==
               [(i, p) for i in range(10) for p in (.04, .1)], "component trial")
    data = (base / "component" / "focus-stock.jsonl").read_text().splitlines()
    header, *switches = map(json.loads, data)
    verify(header["default"] == .04 and header["wm"] == "Openbox 3.6.1", "component WM")
    expected = sorted([(.04, 0, 0), (.10, 0, 0), (.04, .025, 0), (.04, 0, .25)])
    verify(len(switches) == 32 and sum(r["ok"] for r in switches) == 31, "component switches")
    for i in range(8):
        verify(sorted((r["pause"],r["interval"],r["settle"]) for r in switches if r["block"] == i)
               == expected, "missing switch")
    gui = base / "installed"
    m = json.loads((gui / "manifest.json").read_bytes())
    data = (gui / m["file"]).read_bytes()
    verify(m["sha256"] == sha(data) and m["revision"] == OPT, "installed artifact")
    events = [r["event"] for r in json.loads(data) if r["event"].endswith("-ok")]
    verify(events == [t + "-ok" for t in ("form", "calculator", "unicode", "multi", "recovery", "office")],
           "incomplete installed GUI regression")


def check_artifacts(run, folder, check_png):
    suite, prefix = CAMPAIGNS[run]
    jobs = list(read(RAW / run))
    manifest = jobs[0][0]
    head = manifest["head"]
    verify(head.startswith(prefix) and re.fullmatch("[a-f0-9]{40}", head), "unexpected source")
    plan = analyze.plan_for(head)
    verify(plan["suite"] == suite and manifest["run"] == run, "campaign ID")
    verify(sorted(job["seed"] for _, job, _ in jobs) == sorted(plan["seeds"]), "seed coverage")
    if plan.get("candidate"):
        pin = SWITCH if plan.get("noninteractive") else BOX if plan.get("openbox") else OPT
        verify(plan["candidate"] == pin, "wrong candidate")
        if plan.get("noninteractive"):
            original = analyze.plan_for("c570aae")
            verify(plan["seeds"] == original["seeds"] and plan["openbox"], "changed comparison seeds")
    for m, job, files in jobs:
        verify(job["files"] and re.fullmatch("[a-f0-9]{64}", job["zip_sha256"]), "missing artifact")
        host = files["host"][0]
        verify(host["chrome_sha256"] == CHROME and host["own"] == OWN and host["t3"] == T3,
               "changing release or Chrome")
        verify(host["harness"] == head and host["run"] == run and host["suite"] == suite and
               host["seed"] == job["seed"], "wrong host")
        if suite == "smoke":
            arms = check_host(m, job, files, plan)
            check_limits(host, [files[a][0]["limits"] for a in arms])
            verify(files["own"][0]["passed"] and files["t3"][0]["error"] == "mcp:display", "smoke result")
    states = Counter(job["status"] for _, job, _ in jobs)
    verify(set(states) <= {"failure", "success"} and
           manifest["conclusion"] == ("failure" if states["failure"] else "success"), "job status")
    if suite in ("pilot", "baseline", "rerun", "combined"):
        analyze.analyze(RAW / run, folder)
    elif suite not in ("smoke", "preflight"):
        supplemental.analyze(RAW / run, folder, check_png)
    return states


def contents(folder):
    return {p.name: sha(p.read_bytes()) for p in folder.iterdir()} if folder.exists() else {}


def check_all(runs, regen, check_png=False):
    check_patches()
    component_and_gui()
    if not runs:
        verify(set(CAMPAIGNS) == {p.name for p in RAW.iterdir()}, "unexpected or missing campaign")
        runs = list(CAMPAIGNS)
    counts = Counter()
    with TemporaryDirectory() as tmp:
        for run in runs:
            expected = ROOT / "results" / run
            output = expected if regen else Path(tmp) / run
            counts += check_artifacts(run, output, check_png)
            verify(contents(expected) == contents(output), "derived result drift in " + run)
    print(f"Verified {len(runs)} campaigns, {sum(counts.values())} seed jobs, including "
          f"{counts['failure']} with failure status. Verified all three product commits plus separate GUI and component evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regenerate", action="store_true", help="write derived tables instead of comparing")
    parser.add_argument("--check-png", action="store_true", help="also regrade the crops with Pillow")
    parser.add_argument("runs", nargs="*", help="default is every recorded campaign")
    args = parser.parse_args()
    check_all(args.runs, args.regenerate, args.check_png)

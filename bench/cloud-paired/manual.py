#!/usr/bin/env python3
"""Combine reports from a manual, one-VM-per-seed reproduction of a grid."""
import argparse
import gzip
import json
from pathlib import Path
import re

from analyze import analyze, plan_for
from audit import verify
from collect import ARMS, sha


def archive(source, out):
    # Each VM contributes its own unedited host and arm files plus the exit
    # status of vm.sh. Never assign an Actions job ID or ZIP hash to a manual run.
    first = next(source.glob("*/host.jsonl"))
    header = json.loads(first.read_bytes().splitlines()[0])
    head = header["harness"]
    verify(re.fullmatch("[a-f0-9]{40}", head), "harness ID")
    plan = plan_for(head)
    verify(plan["suite"] in ("baseline", "rerun", "combined"), "expected a primary grid")
    verify({p.name for p in source.iterdir()} == set(map(str, plan["seeds"])), "seed folders")
    raw = out / "raw" / "manual"
    raw.mkdir(parents=True)
    jobs = []
    for seed in plan["seeds"]:
        folder = source / str(seed)
        status = int((folder / "exit.txt").read_text())
        files = {}
        for f in sorted(folder.glob("*.jsonl")):
            verify(f.stem in ("host", *ARMS), "unexpected file")
            data = f.read_bytes()
            name = f"{seed}-{f.name}.gz"
            files[name] = sha(data)
            (raw / name).write_bytes(gzip.compress(data, mtime=0))
        jobs.append(dict(job=f"vm-{seed}", seed=seed, status="failure" if status else "success", files=files))
    manifest = dict(run="manual", head=head, jobs=jobs)
    (raw / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory with one subfolder per decimal seed")
    parser.add_argument("out", type=Path, help="fresh output directory outside the source")
    args = parser.parse_args()
    analyze(archive(args.source, args.out), args.out / "results")

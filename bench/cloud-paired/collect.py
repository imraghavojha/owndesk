#!/usr/bin/env python3
"""Verify GitHub's archive digest before storing the unmodified JSONL payloads."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
REPO = "imraghavojha/owndesk"
BRANCH = "cloud/owndesk-t3os-paired"
ARMS = ("own", "t3", "opt", "box", "rc3")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def api(resource):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/actions/runs/{resource}"]))


def unpack(archive, out, run, artifact, head):
    if artifact["digest"] != "sha256:" + sha(archive.read_bytes()):
        raise ValueError("GitHub ZIP SHA-256 mismatch")
    seed = int(artifact["name"].split("-")[-1])
    hashes = {}
    with zipfile.ZipFile(archive) as z:
        header = json.loads(z.read("host.jsonl").splitlines()[0])
        if (header["run"], header["seed"], header["harness"]) != (str(run), seed, head):
            raise ValueError("wrong run/seed/commit")
        for name in sorted(z.namelist()):
            if name not in {s + ".jsonl" for s in ("host", "profile", *ARMS)}:
                raise ValueError(f"unexpected ZIP member {name!r}")
            data = z.read(name)
            for line in data.splitlines():
                record = json.loads(line)
                if record.get("seed", seed) != seed:
                    raise ValueError("seed mismatch")
            file = f"{seed}-{name}.gz"
            hashes[file] = sha(data)
            target = out / file
            if target.exists() and gzip.decompress(target.read_bytes()) != data:
                raise ValueError("refusing to replace different results")
            target.write_bytes(gzip.compress(data, mtime=0))
    return hashes


def collect(run, source, dest):
    meta = api(run)
    if meta["head_branch"] != BRANCH or meta["status"] != "completed" or meta["name"] != "Paired desktop lab":
        raise ValueError("not a completed paired run on this branch")
    jobs = api(f"{run}/jobs?per_page=100")["jobs"]
    rows = []
    out = dest / run
    out.mkdir(exist_ok=True, parents=True)
    if source is None:
        source = Path.cwd() / "artifacts"
    path = source / run
    path.mkdir(exist_ok=True, parents=True)
    artifacts = api(f"{run}/artifacts?per_page=100")["artifacts"]
    for job in sorted(jobs, key=lambda j: j["id"]):
        found = re.fullmatch(r"pair \((\d+)\)", job["name"])
        if not found:
            continue
        seed = int(found[1])
        row = dict(job=job["id"], seed=seed, status=job["conclusion"], files={})
        rows.append(row)
        matches = [a for a in artifacts if a["name"] == f"paired-{seed}"]
        if not matches:
            continue  # retain missing jobs as such
        artifact, = matches
        row.update(artifact=artifact["id"], zip_sha256=artifact["digest"].removeprefix("sha256:"))
        archive = path / f"paired-{seed}.zip"
        if not archive.exists():
            with archive.open("xb") as stream:
                subprocess.run(["gh", "api", f"repos/{REPO}/actions/artifacts/{artifact['id']}/zip"],
                               stdout=stream, check=True)
        row["files"] = unpack(archive, out, run, artifact, meta["head_sha"])
    obj = dict(run=run, head=meta["head_sha"], conclusion=meta["conclusion"], jobs=rows)
    (out / "manifest.json").write_text(json.dumps(obj, indent=2) + "\n")
    print(run, meta["conclusion"], len(rows), "jobs", sum(bool(r["files"]) for r in rows), "artifacts")


def read(run_dir):
    manifest = json.loads((run_dir / "manifest.json").read_text())
    expected = {"manifest.json"}
    for job in manifest["jobs"]:
        files = {}
        for name, checksum in job["files"].items():
            expected.add(name)
            data = gzip.decompress((run_dir / name).read_bytes())
            if sha(data) != checksum:
                raise ValueError("damaged evidence: " + name)
            files[name.split("-")[1].split(".")[0]] = list(map(json.loads, data.splitlines()))
        yield manifest, job, files
    if expected != {p.name for p in run_dir.iterdir()}:
        raise ValueError("unexpected files in " + str(run_dir))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", help="numeric workflow run IDs")
    parser.add_argument("--source", type=Path, help="optional cache of RUN/paired-SEED.zip")
    parser.add_argument("--dest", type=Path, default=RAW)
    args = parser.parse_args()
    for run in args.runs:
        if not run.isdecimal():
            parser.error("expected numeric run ID")
        collect(run, args.source, args.dest)
        list(read(args.dest / run))

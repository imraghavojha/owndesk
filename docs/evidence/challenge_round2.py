"""Challenge archive integrity and the independent first-input grades on disposable copies."""
from contextlib import redirect_stderr
from copy import deepcopy
import csv
import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import round2


def challenge():
    src = next(x for x in round2.inventory() if x["plan"] == "first" and x["control"] == "optimized" and x["ci"] == "success")
    _, original = round2.read(src)
    with TemporaryDirectory() as tmp, patch.object(round2, "ROOT", Path(tmp)), patch.object(round2, "MANIFEST", None):
        root = Path(tmp)
        (root / "first").mkdir()
        table = root / "runs.csv"
        target = root / "first" / "1.jsonl.gz"

        def replace(rows, status="success"):
            data = b"".join((json.dumps(r) + "\n").encode() for r in rows)
            target.write_bytes(gzip.compress(data, mtime=0))
            table.write_text(f"control,run,plan,first,ci,sha256\noptimized,1,first,{src['first']},{status},{sha256(data).hexdigest()}\n")
            round2.MANIFEST = sha256(table.read_bytes()).hexdigest()

        def reject(reason):
            try:
                with redirect_stderr(StringIO()):
                    round2.trials("first")
            except ValueError as exc:
                if reason not in str(exc):
                    raise
                print("Rejected", reason)
                return
            raise AssertionError(f"missed {reason}")

        replace(original)
        assert round2.trials("first") == [target]
        table.write_text(table.read_text() + "\n")
        reject("inventory changed")
        replace(original)
        target.write_bytes(gzip.compress(b"{}\n"))
        reject("record checksum")
        # Also challenge semantics with both hashes deliberately recomputed.
        tests = [
            ("wrong workload or release", dict(revision="a"*40)),
            ("wrong workload or release", dict(revision=round2.report.HISTORICAL)),
            ("wrong resources", dict(limit_bytes=0)),
            ("configuration changed", dict(runner={})),
            ("wrong first-input grade", dict(input=0, entered=False)),
            ("wrong first-input grade", dict(paste=2)),
            ("wrong first-input grade", dict(untouched=False)),
            ("invalid exception", dict(failed="TimeoutError")),
            ("missing startup time", dict(visible_ms=999999)),
            ("CI success with missing or failed samples", dict(ok=False, exact=False, entered=False, input=0)),
        ]
        for reason, change in tests:
            rows = deepcopy(original)
            rows[-1].update(change)
            replace(rows)
            reject(reason)
        replace(original[:20] + original[28:])
        reject("missing or reordered starts")
        replace(original[:20] + original[28:], "failure")
        reject("no complete trials")
        out = StringIO()
        with redirect_stderr(StringIO()):
            assert not round2.trials("first", csv.writer(out))
        result, = csv.reader(StringIO(out.getvalue()))
        assert result[9:11] == ["8", "0"]
        print("PASS clean copy, independent grades and eight unrun inputs kept out of performance results")


def challenge_grades():
    import grades

    root = grades.ROOT / "checks"
    with (grades.ROOT / "history" / "runs.csv").open() as stream:
        jobs = {r["run"]: r for r in csv.DictReader(stream)}
    caught = 0

    def reject(read, changed, expected):
        nonlocal caught
        try:
            read(changed.splitlines())
        except ValueError as exc:
            if expected not in str(exc):
                raise
            caught += 1
        else:
            raise AssertionError(f"missed {expected}")

    for path in sorted(root.glob("*-tasks.txt")):
        body = path.read_text()
        job = jobs[path.stem.split("-")[0]]

        def parse(lines):
            return grades.grades(lines, job, job["selected_control"], csv.writer(StringIO()))

        assert parse(body.splitlines()) == 0
        reject(parse, body.partition("Graded tasks ")[0], "missing task round")
        reject(parse, body.replace(f"release {round2.CANDIDATE[:7]}", "release 0000000", 1), "release mismatch")
        reject(parse, body.replace("actions=704", "actions=703", 1), "inconsistent grader total")
        reject(parse, body.replace("SAFE form ms=", "SAFE office ms=", 1), "missing GUI task")
    for suite, good, bad, reason in [
        ("transfers", "correct=1200", "correct=1199", "incorrect transfers"),
        ("faults", "restored=1", "restored=0", "delayed input"),
        ("extended", "REJECTED overbook", "ACCEPTED overbook", "missing mutant"),
        ("isolation", "reads=16", "reads=15", "incomplete browsers"),
    ]:
        path, = root.glob(f"*-{suite}.txt")
        body = path.read_text()
        grades.check(body.splitlines(), suite)
        reject(lambda lines: grades.check(lines, suite), body.replace(good, bad, 1), reason)
    assert caught == 20
    print("PASS 20 changed installed records rejected")


if __name__ == "__main__":
    challenge()
    challenge_grades()

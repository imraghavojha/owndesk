"""Prove the reporter rejects bad evidence, using temporary copies of one complete run."""
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from summarize import ROOT, report


def reject(paths, expected):
    try:
        with redirect_stderr(StringIO()):
            report.collect(paths, report.HISTORICAL)
    except ValueError as exc:
        if expected not in str(exc):
            raise
        print("Rejected", str(exc))
        return
    raise AssertionError(f"Reporter missed {expected}")


def change_quota(rows, _):
    for row in rows:
        row["runner"]["quota"] = row["runner"]["period"]


def main():
    source = ROOT / "48971099251.jsonl.gz"
    report.collect([source], report.HISTORICAL)
    original, _, _ = report.read_run(source, report.HISTORICAL)
    controls = [
        ("failed samples", lambda _, c: c.update(phase="trace", success=False, failures=["TimeoutError"])),
        ("reordered run with 95 rows", lambda rows, c: rows.remove(c)),
        ("reordered run with 96 rows", lambda rows, _: rows.reverse()),
        ("mixed releases", lambda _, c: c.update(revision=report.HISTORICAL)),
        ("invalid trace", lambda _, c: c["timings"]["warm_ms"].pop()),
        ("unsupported slice peak reset", lambda _, c: c.update(teardown_peak_bytes=None)),
        ("wrong desktop count", lambda _, c: c["settled"]["desktops"].pop()),
        ("short idle observation", lambda _, c: c["idle"].update(seconds=7.99)),
        ("browser children", lambda _, c: c["settled"]["processes"].update(chrome=4)),
        ("MCP process count", lambda _, c: c["post"]["processes"].update(front=3)),
        ("PSS mismatch", lambda _, c: c["settled"]["pss_kib"].update(worker=122)),
        ("runner or limits changed", lambda _, c: c["runner"].update(cores=[0])),
        ("CPU limit", change_quota),
        ("OOM kill", lambda _, c: c["service"][0]["events"].update(oom_kill=1)),
    ]
    with TemporaryDirectory() as directory:
        copy = Path(directory) / "metrics.jsonl"
        for expected, mutate in controls:
            rows = deepcopy(original)
            sample = next(r for r in rows if r["arm"] == "B" and r["mode"] == "chrome" and r["count"] == 4)
            mutate(rows, sample)
            copy.write_text("".join(json.dumps(row) + "\n" for row in rows))
            reject([copy], expected)
        copy.write_text("".join(json.dumps(row) + "\n" for row in original))
        report.collect([copy], report.HISTORICAL)
        reject([source, copy], "duplicate run")
    print(f"PASS original and clean copy accepted, {len(controls) + 1} invalid comparisons rejected")


if __name__ == "__main__":
    main()

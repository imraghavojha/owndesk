"""Synthetic counters only. Disappearing and reused TIDs must never subtract another thread's work."""
from contextlib import redirect_stderr
from io import StringIO
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from meter import Snapshot, TICKS, interval
from report import MODES, ORIGINAL, read_run, stats

a = Snapshot(host={"some_us": 5})
b = Snapshot(host={"some_us": 6})
worker = (2, 10, 2, 10, "worker")
a.tasks[worker] = 1_000_000_000, 37
b.tasks[worker] = 1_000_000_500, 40
a.waited[(2, 10, "worker")] = 5
b.waited[(2, 10, "worker")] = 7
a.tasks[(3, 10, 4, 20, "chrome")] = 1_000_000_001, 500
b.tasks[(3, 10, 4, 60, "chrome")] = 1_500_000, 1
diff = interval(a, b, .08, 8)
assert diff["direct_cpu_s"] == 2/TICKS + .0000005
assert diff["app_cpu_s"] == .0015 and diff["cpu_s"] == .08
assert diff["schedules"] == {"worker": 3, "chrome": 1}
assert diff["exited_threads"] == 1 and diff["host_change"] == {"some_us": 1}
print("PASS synthetic scheduling and CPU counter deltas")

# Never publish an unmatched run, or silently discard a failed attempt.
assert stats(range(1, 21))[:3] == (20, 10.5, 19)
rows = []
for i, arm in enumerate("BABA"):
    for mode in MODES:
        for returning in ([False] if mode == "bare" else [False, True]):
            rows.append(dict(arm=arm, revision=ORIGINAL if arm == "A" else "f"*40, repeat=i,
                             success=True, phase="done", count=1, mode=mode, returning=returning,
                             cores=[0, 1], hz=100, idle_s=8, settle_s=6, starts=[{}], stop_ms=[1],
                             service=[dict(events=dict(oom_kill=0))], settled=dict(desktops=[{}]),
                             timings=dict(warm_ms=[1]*6), handoff={}))
with TemporaryDirectory() as folder:
    path = Path(folder) / "metrics.jsonl"
    for example in (rows, rows[:-1], rows+[rows[0]], rows[:-1]+[dict(rows[-1], cores=[1, 2])],
                    rows[:-1]+[dict(rows[-1], success=False, phase="trace", failures=["TimeoutError"])]):
        path.write_text("".join(json.dumps(row)+"\n" for row in example))
        try:
            with redirect_stderr(StringIO()) as errors:
                read_run(path)
        except ValueError:
            assert example is not rows
            if not example[-1]["success"]:
                assert "TimeoutError" in errors.getvalue()
        else:
            assert example is rows
print("PASS matched report controls")


# Early exit and silent skips must fail even if an earlier check printed PASS.
with TemporaryDirectory() as d:
    example = Path(d) / "e2e.py"
    for count, extra, ok in [(2, "", True), (1, "", False), (3, "", False), (2, "SKIP desktop", False),
                              (2, "  unsupported here", False), (0, "", False)]:
        example.write_text(f"print('PASS fixture-private\\n' * {count}); print({extra!r})")
        child = subprocess.run([sys.executable, Path(__file__).with_name("check.py"), sys.executable, example, d],
                               text=True, capture_output=True, timeout=10)
        assert (child.returncode == 0) == ok
        assert "fixture-private" not in child.stdout + child.stderr
print("PASS incomplete, skipped and unsupported installed checks are rejected")

"""One-variable diagnostic trials on a disposable user. No settings survive an arm."""
from contextlib import contextmanager
import os
import time

from report import ORIGINAL, require, validate_snapshot, values

# Only process configuration changes. All release files and operations remain identical.
TRIALS = {
    "control": {},
    "one-arena": {"MALLOC_ARENA_MAX": "1"},
    "python-libc": {"PYTHONMALLOC": "malloc"},
    "trim": {"MALLOC_TRIM_THRESHOLD_": "65536"},
    "python-lines": {"PYTHONNODEBUGRANGES": "1"},
    "plugin-scan": {"PYDANTIC_DISABLE_PLUGINS": "__all__"},
    "node-small": {"NODE_OPTIONS": "--max-semi-space-size=1"},
    "node-medium": {"NODE_OPTIONS": "--max-semi-space-size=4"},
    "node-auto-arenas": {"MALLOC_ARENA_MAX": "0"},
    "node-default": {"NODE_OPTIONS": "", "MALLOC_ARENA_MAX": "0"},
}


def trials(arm, repeat):
    names = list(TRIALS) if arm == "B" else ["control"]
    if repeat >= 2:
        names.reverse()
    for name in names:
        if not name.startswith("node-"):
            yield name, "idle"
        if name not in {"python-lines", "plugin-scan"}:
            yield name, "chrome"


@contextmanager
def setting(name):
    from runtime import ctl

    env = TRIALS[name]
    # Both the MCP front and the actual user services must see the same trial.
    require(not env.keys() & os.environ.keys(), "pre-existing setting")
    if env:
        ctl("set-environment", *(key + "=" + value for key, value in env.items()))
        os.environ.update(env)
    try:
        yield
    finally:
        if env:
            ctl("unset-environment", *env)
            for key in env:
                del os.environ[key]


async def forms(lab, session, threads, groups, post):
    """Expose GC costs beyond the six-key trace. All traffic stays inside a data URL."""
    import meter

    start = time.monotonic()
    cpu = meter.cpu()
    result = await lab.ask(session, """
box = p.get_by_role("textbox")
for n in range(120):
    value = f'Team {n} Tokyo'
    box.fill(value)
    assert box.input_value() == value
    assert 'textbox' in p.locator("body").aria_snapshot()
log(box.input_value())""")
    seconds = time.monotonic() - start
    spent = meter.cpu() - cpu
    require(result == "Team 119 Tokyo", "lost form input")
    end = meter.snapshot(threads, groups)
    return dict(meter.interval(post, end, spent, seconds), pss_kib=end["pss_kib"], actions=120)


def summary(path, control=ORIGINAL):
    """Print cohort medians only after validating both trial orders."""
    from collections import defaultdict
    import json
    from statistics import median

    with open(path) as stream:
        rows = [json.loads(line) for line in stream]
    require(rows and rows[0]["arm"] in ("A", "B"), "empty study")
    order = "ABAB" if rows[0]["arm"] == "A" else "BABA"
    expected = [(index, arm, name, mode) for index, arm in enumerate(order) for name, mode in trials(arm, index)]
    require([(r["repeat"], r["arm"], r["trial"], r["mode"]) for r in rows] == expected, "unmatched trials")
    results = defaultdict(list)
    revisions = {}
    for r in rows:
        arm, sha = r["arm"], r["revision"]
        require(revisions.setdefault(arm, sha) == sha and (arm == "A") == (sha == control), "wrong release")
        require(r["plan"] == "study" and r["success"] and r["phase"] == "done", "failed study")
        require(r["runner"] == rows[0]["runner"] and len(r["cores"]) == 2 and r["count"] == 1
                and not r["returning"] and r["idle_s"] == 8 and r["settle_s"] == 6, "configuration changed")
        validate_snapshot(r["settled"], 1, r["mode"])
        series = values(r)
        sample = [series[k][0] for k in ("whole_mib", "direct_mib", "Xtigervnc_mib", "front_mib",
                                         "worker_mib", "playwright_mib", "cold_ms", "idle_cpu_s", "trace_cpu_s")]
        if r["mode"] == "chrome":
            form = r["forms"]
            require(form["actions"] == 120, "incomplete browser trace")
            sample.extend((form["cpu_s"], form["live_cpu_s"]["playwright"], form["pss_kib"]["playwright"]/1024))
        results[(r["mode"], arm, r["trial"])].append(sample)
    print("Mode arm trial n whole_MiB direct_MiB X_MiB front_MiB worker_MiB driver_MiB cold_ms "
          "idle_cpu_s trace_cpu_s [forms_cpu_s driver_cpu_s driver_after_MiB]")
    for key, pairs in sorted(results.items()):
        print(*key, len(pairs), *(round(median(series), 5) for series in zip(*pairs)))


if __name__ == "__main__":
    import sys
    from report import HISTORICAL
    summary(sys.argv[1], HISTORICAL if sys.argv[2:] == ["--historical"] else ORIGINAL)

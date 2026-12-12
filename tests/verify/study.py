"""One-variable diagnostic trials on a disposable user. No settings survive an arm."""
from contextlib import contextmanager
import os
import time

import meter

from lab import require
from runtime import ctl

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
    "node-nursery": {"NODE_OPTIONS": "--max-semi-space-size=2"},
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

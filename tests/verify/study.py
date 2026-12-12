"""One-variable diagnostic trials on a disposable user. No settings survive an arm."""
from contextlib import contextmanager
import os

from lab import require
from runtime import ctl

# Only process configuration changes. All release files and operations remain identical.
TRIALS = {
    "control": {},
    "one-arena": {"MALLOC_ARENA_MAX": "1"},
    "python-libc": {"PYTHONMALLOC": "malloc"},
    "trim": {"MALLOC_TRIM_THRESHOLD_": "65536"},
    "node-nursery": {"NODE_OPTIONS": "--max-semi-space-size=2"},
}


def trials(arm, repeat):
    names = list(TRIALS) if arm == "B" else ["control"]
    if repeat >= 2:
        names.reverse()
    for name in names:
        modes = ["chrome"] if name == "node-nursery" else ["idle", "chrome"]
        for mode in modes:
            yield name, mode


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

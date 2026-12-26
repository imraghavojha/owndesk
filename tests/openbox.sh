#!/usr/bin/env bash
# Run only in a private Xvfb instance. Verify the foreground, never type into a decoy.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
source lib/session
runtime=$(mktemp -d)
trap 'rm -r -- "$runtime"' EXIT
openbox_config
HOME=$runtime XDG_CONFIG_HOME=$runtime/config XDG_RUNTIME_DIR=$runtime \
    xvfb-run -a dbus-run-session -- mcp/.venv/bin/python -IB - "$runtime/openbox-rc.xml" <<'PY'
from contextlib import ExitStack
from pathlib import Path
import shlex
import subprocess
import sys
import time
import pyautogui as gui

def start(*args):
    proc = stack.enter_context(subprocess.Popen(args))
    stack.callback(proc.terminate)
    return proc

def wait_for(argv, expected, seconds):
    deadline = time.monotonic() + seconds
    while True:
        result = subprocess.run(argv, capture_output=True, timeout=2, text=True)
        if result.returncode == 0 and expected in result.stdout.splitlines():
            return
        if time.monotonic() >= deadline:
            raise AssertionError(f"expected {expected!r}, observed {result.stdout!r}")
        time.sleep(.02)

gui.PAUSE = .005
focus = ["xdotool", "getactivewindow", "getwindowname"]
with ExitStack() as stack:
    # wmctrl can see Openbox before it starts handling map requests.
    ready = Path(sys.argv[1]).with_name("wm.ready")
    start("openbox", "--sm-disable", "--config-file", sys.argv[1],
          "--startup", shlex.join(["/usr/bin/touch", str(ready)]))
    deadline = time.monotonic() + 6
    while not ready.exists():
        assert time.monotonic() < deadline, "Openbox did not complete startup"
        time.sleep(.005)
    wait_for(["env", "LC_ALL=C", "wmctrl", "-m"], "Name: Openbox", 6)
    for name in ("target", "decoy"):
        start(sys.executable, "-IB", "-c",
              "import tkinter as tk,sys; root=tk.Tk(); root.title(sys.argv[1]); root.mainloop()", name)
        wait_for(focus, name, 6)
    for i in range(24):
        gui.hotkey("alt", "tab")
        wait_for(focus, "decoy" if i % 2 else "target", 1)
print("PASS Openbox rapid Alt+Tab reaches the intended window 24 times")
PY

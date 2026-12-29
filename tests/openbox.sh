#!/usr/bin/env bash
# Run only in a private Xvfb instance. Verify the foreground, never type into a decoy.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
runtime=$(mktemp -d)
trap 'rm -r -- "$runtime"' EXIT
HOME=$runtime XDG_CONFIG_HOME=$runtime/config XDG_RUNTIME_DIR=$runtime \
    xvfb-run -a dbus-run-session -- mcp/.venv/bin/python -IB - "$runtime/openbox-rc.xml" <<'PY'
from contextlib import ExitStack
from pathlib import Path
import os
import runpy
import shlex
import subprocess
import sys
import time
import tkinter as tk
import pyautogui as gui

sys.path.insert(0, "mcp")
import worker

worker.bound_display = os.environ["DISPLAY"]
worker.bound_authority = os.environ["XAUTHORITY"]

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
    runpy.run_path("lib/session-setup.py")["openbox_config"](Path(sys.argv[1]).parent)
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
        before = worker.open_windows()
        app = start(sys.executable, "-IB", "-c",
                    "import tkinter as tk,sys; root=tk.Tk(); root.title(sys.argv[1]); root.mainloop()", name)
        known = {f"{xid:#010x}" for xid in before}
        window = worker.launcher().wait_window("tk", app.pid, known, 6, new_only=True)
        assert window and window.title == name, window
        wait_for(focus, name, 6)
        change = worker.window_changes(before, "")
        if name == "target":
            assert not change
        else:
            assert '"decoy"' in change and '"target"' not in change, change
            assert not worker.window_changes(before, worker.windows())
    for i in range(24):
        before = worker.open_windows()
        gui.hotkey("alt", "tab")
        name = "decoy" if i % 2 else "target"
        wait_for(focus, name, 1)
        change = worker.window_changes(before, "")
        assert f'"{name}"' in change and change.count("[focused]") == 1, change
        assert not worker.window_changes(worker.open_windows(), "")

    root = tk.Tk()
    entry = tk.Text(root)
    entry.pack()
    root.update()
    entry.focus_force()
    root.update()
    text = '<Line id="A-17">\nValue: $10\n</Line>'
    worker.type_text(text)
    root.update()
    assert entry.get("1.0", "end-1c") == text, entry.get("1.0", "end-1c")
    root.destroy()
print("PASS Openbox window matching, rapid Alt+Tab and mixed-case text with punctuation")
PY

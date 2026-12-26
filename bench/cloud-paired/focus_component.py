"""Isolate Alt+Tab delivery on an empty Xvfb. No desktop product or MCP score."""
import argparse
from contextlib import contextmanager
from importlib.metadata import version
import json
import os
from pathlib import Path
import random
import runpy
import subprocess
import time


def inspect(*args):
    result = subprocess.run(args, timeout=2, capture_output=True, text=True)
    return result.stdout.strip() if not result.returncode else ""


@contextmanager
def child(*args):
    with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as proc:
        try:
            yield
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=4)


def wait(read, seconds):
    t = time.monotonic()
    while not read():
        if time.monotonic() - t >= seconds:
            return False
        time.sleep(.025)
    return True


def front(name):
    return name in inspect("xdotool", "getactivewindow", "getwindowname")


def test(worker):
    home = Path.home()
    if os.environ.get("PAIRED_TEST_XVFB") != "yes" or not os.environ.get("DISPLAY", "").startswith(":"):
        raise RuntimeError("Requires an isolated Xvfb, D-Bus session and temporary HOME")
    if not (home / ".paired-disposable").is_file() or inspect("wmctrl", "-m"):
        raise RuntimeError("Need a fresh synthetic display and disposable home")
    with child("openbox", "--sm-disable"):
        if not wait(lambda: "Name: Openbox" in inspect("wmctrl", "-m"), 5):
            raise RuntimeError("Openbox not ready")
        module = runpy.run_path(str(worker))["input_modules"]()
        print(json.dumps(dict(event="component", role="focus", default=module.PAUSE,
                              pyautogui=version("PyAutoGUI"), wm=inspect("openbox", "--version").splitlines()[0],
                              editor=inspect("dpkg-query", "-W", "-f=${Version}", "mousepad"))), flush=True)
        settings = [(.04, 0, 0), (.10, 0, 0), (.04, .025, 0), (.04, 0, .25)]
        rng = random.Random(17202)
        for i in range(8):
            rng.shuffle(settings)
            for j, (pause, interval, settle) in enumerate(settings):
                module.PAUSE = pause
                first, second = (home / f"lab{i}-{j}{suffix}.txt" for suffix in ("", "-hold"))
                first.touch(exist_ok=False)
                second.write_text("do not change\n")
                row = dict(event="switch", block=i, position=j, pause=pause, interval=interval, settle=settle)
                with child("mousepad", "--disable-server", first):
                    if not wait(lambda: front(first.name), 5):
                        row.update(error="editor1")
                    else:
                        with child("mousepad", "--disable-server", second):
                            if not wait(lambda: front(second.name), 5):
                                row.update(error="editor2")
                            else:
                                time.sleep(settle)
                                t = time.monotonic()
                                module.hotkey("alt", "tab", interval=interval)
                                ok = wait(lambda: front(first.name), 1)
                                row.update(ok=ok, ms=round(1000*(time.monotonic()-t), 3),
                                           hold=bool(not ok and front(second.name)))
                print(json.dumps(row), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    test(parser.parse_args().worker)

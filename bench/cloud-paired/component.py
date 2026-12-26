"""Worker-only pacing check for a disposable Xvfb. Not an MCP or task result."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import random
import runpy
import time
import tkinter as tk


def main(worker):
    if os.environ.get("PAIRED_TEST_XVFB") != "yes" or not os.environ.get("DISPLAY", "").startswith(":"):
        raise RuntimeError("Use a separate Xvfb with a temporary HOME as described in README")
    ui = tk.Tk()
    box = tk.Text(ui)
    box.pack()
    saves = []
    box.bind("<Control-s>", lambda event: saves.append(box.get("1.0", "end-1c")) or "break")
    ui.update()
    box.focus_force()
    ui.update()
    module = runpy.run_path(str(worker))["input_modules"]()
    default = module.PAUSE
    assert module.FAILSAFE
    print(json.dumps(dict(event="component", default=default, package=version("PyAutoGUI"))))
    rnd = random.Random(17)
    for i in range(10):
        sequence = [.1, .04] if i % 2 == 0 else [.04, .1]
        quantity = str(rnd.randrange(11, 20)) if i < 8 else ("22" if i == 8 else "77")
        for pause in sequence:
            # Use the caller-settable attribute. Do not modify fail-safe checks.
            module.PAUSE = pause
            box.delete("1.0", "end")
            box.insert("1.0", "start")
            ui.update()
            previous = len(saves)
            start = time.monotonic()
            module.hotkey("ctrl", "end")
            module.hotkey("enter")
            module.write(quantity)
            module.hotkey("ctrl", "s")
            elapsed = (time.monotonic() - start) * 1000
            # Deliberately drain the Tk event queue after injection. This
            # isolates pacing. It cannot measure a real app's response time.
            ui.update()
            assert saves[previous:] == ["start\n" + quantity] and module.PAUSE == pause
            print(json.dumps(dict(event="pacing", i=i, pause=pause, repeat=quantity[0] == quantity[1],
                                  ms=round(elapsed, 3), received_once=True)))
    ui.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    main(parser.parse_args().worker)

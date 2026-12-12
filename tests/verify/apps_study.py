"""Challenge native inputs reported by the blinded pilot, on both installed releases."""
import asyncio
import json
from pathlib import Path
import re
import sys
import time

from gui import Driver, calculator_value, inputs, paste
from lab import HOME, RESULTS, elapsed, leaves, require, run_lab, until
from runtime import argv, pids, verify_desktop
from tasks import grade


async def arithmetic(lab, row):
    t = lab.new("digits")
    row["trials"] = []
    async with lab.connect(t) as s:
        driver = Driver(lab, t, s, {("galculator",)}, "")
        await driver.launch(("galculator",), "galculator")
        verify_desktop(lab.release, t)
        for index in range(4):
            delays = [0, .015, .05, .08, .1, .125, .15, .2]
            for delay in (delays if index % 2 == 0 else reversed(delays)):
                await driver.send("pyautogui.press('esc')")
                await driver.send(f"""pyautogui.write('22', interval={delay})
pyautogui.press('*')
pyautogui.write('13', interval={delay})
pyautogui.press('enter')""")
                result = calculator_value(lab, t).strip()
                record = dict(delay=delay, correct=result=="286", dropped=result=="26")
                row["trials"].append(record)
                lab.event("digits", delayed=int(bool(delay)), ok=int(record["correct"]), dropped=int(record["dropped"]))
    lab.stop(t)
    require(all(t["correct"] for t in row["trials"]), "dropped calculator input")


def office_pid(group):
    for pid in pids(group):
        try:
            cmd = argv(pid)
            if cmd and Path(cmd[0]).name == "soffice.bin":
                return pid
        except (FileNotFoundError, ProcessLookupError):
            pass
    return None


async def office(lab, row):
    t = lab.new("import")
    root = HOME / t
    root.mkdir()
    path, allowed, _, items, *_ = inputs("office", 742936, root)
    cells = ["item\tqty\trate\tcost"]
    cells += [f"{k}\t{q}\t{r}\t=B{i}*C{i}" for i, (k,q,r) in enumerate(items,2)]
    cells.append("total\t\t\t=SUM(D2:D9)")
    contents = "\n".join(cells)
    async with lab.connect(t) as s:
        d = Driver(lab,t,s,allowed,"")
        await d.launch(("libreoffice", "--calc", str(path)), path.name)
        verify_desktop(lab.release,t)
        group = lab.observe(t)
        pid = office_pid(group)
        require(pid, "no calc")
        tree = await d.send("log(ui(max_lines=250))")
        require('table cell "A1"' in tree, "blank sheet")
        row["phase"] = "paste"
        if row["trial"].startswith("held"):
            # Positive control only. Keep the synthetic owner for the full
            # duration of the dialog instead of restoring it after the paste.
            await lab.ask(s, f"""
owner = subprocess.Popen(['xclip','-selection','clipboard','-in','-quiet'], stdin=subprocess.PIPE,
    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
owner.stdin.write({contents.encode()!r})
owner.stdin.close()
time.sleep(.1)
assert owner.poll() is None
pyautogui.hotkey("ctrl","v")
""")
        else:
            await d.send(paste(contents))
        row["phase"]="dialog"
        await d.focus("text import", timeout=6)
        if row["trial"].endswith("save"):
            await asyncio.sleep(25)
            await d.key("ctrl","s")
        tree = await d.send("log(ui(max_lines=250))")
        ok = re.search(r'push button "OK".*?\((\d+), (\d+)\)',tree)
        require(ok and '"Evaluate formulas" [checked]' in tree and '"Tab" [checked]' in tree, "wrong import")
        row["phase"]="finish"
        await asyncio.sleep(80)
        await d.send(f"pyautogui.click({ok[1]}, {ok[2]})")
        await asyncio.sleep(17)
        check = await d.send("log(ui(max_lines=250))")
        row["timeout"] = "timed out" in check
        await asyncio.sleep(4)
        row["alive"] = office_pid(group) == pid
        if row["alive"]:
            await d.key("ctrl","s")
            try:
                await until(lambda: path.stat().st_size > 2500 or office_pid(group) != pid,timeout=6)
            finally:
                row["alive"] = office_pid(group) == pid
        lab.event("import-result", alive=int(row["alive"]), saved=int(path.stat().st_size > 2500))
        require(row["alive"], "Calc closed")
        row["phase"]="grade"
        grade.cells(grade.sheet(path),items)
    lab.stop(t)
    grade.cells(grade.sheet(path),items)


async def test(lab):
    rev, arm, repeat = sys.argv[2:5]
    failures = 0
    trials = ("digits", "paste-save", "held-save") if int(repeat)<2 else ("digits", "held", "paste")
    for trial in trials:
        row = dict(revision=rev, arm=arm, repeat=int(repeat), trial=trial, phase="open", success=False)
        start = time.monotonic()
        lab.event(trial)
        try:
            await (arithmetic if trial=="digits" else office)(lab,row)
            row.update(success=True,phase="done")
        except Exception as exc:
            row["errors"] = [type(e).__name__ for e in leaves(exc)]
            failures += 1
            lab.cleanup()
        finally:
            row.update(ms=elapsed(start))
            with (RESULTS / "apps.jsonl").open("a") as f:
                print(json.dumps(row), file=f)
    require(not failures,"native failure")


if __name__ == "__main__":
    run_lab(test, "apps")

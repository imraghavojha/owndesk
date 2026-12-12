"""Fresh, independent installed desktops. All submitted task actions use the one MCP python tool."""
import asyncio
import os
from pathlib import Path
import random
import signal
import subprocess
import re
import shutil
import time

from lab import HOME, RESULTS, is_active, elapsed, require, run_lab, until
from runtime import argv, matches, pids, verify_desktop
from tasks import fixtures, grade, policy

TASKS = ("form", "calculator", "unicode", "multi", "recovery", "office")


class Driver:
    def __init__(self, lab, thread, session, launches, url):
        self.lab, self.thread, self.session = lab, thread, session
        self.launches, self.url = launches, url
        self.actions = self.calls = self.retries = 0

    async def send(self, code, *, image=False):
        count = policy.audit(code, self.launches, self.url)
        self.calls += 1
        answer = await self.lab.ask(self.session, code, image=image)
        self.actions += count
        return answer

    async def focus(self, name, timeout=15):
        deadline = time.monotonic() + timeout
        while True:
            windows = await self.send("log(windows())")
            front = windows.splitlines()[0]
            if name.casefold() in front.casefold() and "[focused]" in front:
                return front
            if time.monotonic() >= deadline:
                self.lab.event("focus-miss", **classify(front))
                raise TimeoutError("foreground")
            await asyncio.sleep(.12)

    async def launch(self, command, title):
        args = ", ".join(map(repr, command))
        await self.send(f"log(launch({args}))")
        await self.focus(title)

    async def key(self, *keys):
        await self.send(key(*keys))

    async def interrupt(self):
        # Fault injection belongs to the observer. The application and its document must survive.
        group = self.lab.observe(self.thread)
        targets = []
        for pid in pids(group):
            try:
                if matches(argv(pid), self.lab.release / "mcp/worker.py"):
                    targets.append(pid)
            except (FileNotFoundError, ProcessLookupError):
                continue
        pid, = targets
        with_pid = os.pidfd_open(pid)
        try:
            require(matches(argv(pid), self.lab.release / "mcp/worker.py"), "worker ownership")
            signal.pidfd_send_signal(with_pid, signal.SIGKILL)
        finally:
            os.close(with_pid)
        await until(lambda: not Path(f"/proc/{pid}").exists())


def classify(text):
    return {word: int(word in text.casefold()) for word in
            ("save", "export", "calc", "mousepad", "galculator", "search", "dialog", "warning", "pdf")}


def key(*keys):
    fn = "press" if len(keys) == 1 else "hotkey"
    return f"pyautogui.{fn}(" + ",".join(map(repr, keys)) + ")"


def write(value):
    return f"pyautogui.write({str(value)!r}, interval=0.015)"


def paste(value):
    return f"paste_text({value!r})"


async def fill(driver, fields):
    await driver.send(f"""page = browser()
page.goto({driver.url!r})
log(page.locator('body').aria_snapshot())""")
    await driver.send(f"""page.get_by_label("Customer").fill({fields["customer"]!r})
page.get_by_label("Contact").fill({fields["contact"]!r})
page.get_by_label("Delivery").select_option({fields["delivery"]!r})
page.get_by_label("Memo").fill({fields["memo"]!r})
page.get_by_label("Confirm").check()
page.get_by_role("button", name="Submit order").click()""")


async def edit(driver, path, lines, recover):
    await driver.launch(("mousepad", str(path)), path.name)
    await driver.send(paste(lines[0] + "\nreplace me") + "\n" + key("ctrl", "s"))
    if recover:
        await until(lambda: "replace me" in path.read_text())
        await driver.interrupt()
        await driver.focus(path.name)
    # Use the GUI to replace only the draft line, preserving the first paragraph.
    await driver.send("\n".join([key("ctrl", "end"), key("shift", "home"), paste(lines[1])]))
    for start in range(2, len(lines), 4):
        await driver.focus(path.name)
        await driver.send("\n".join(cmd for line in lines[start:start+4] for cmd in (key("enter"), write(line))))
    await driver.key("ctrl", "s")


async def calc(driver, x, y):
    await driver.launch(("galculator",), "galculator")
    await driver.send("\n".join([write(x), key("*"), write(y), key("enter")]))
    await driver.focus("galculator")


async def multi(driver, fields, path):
    await fill(driver, fields)
    await driver.send("""page.get_by_label('Receipt').click()
page.get_by_label('Receipt').press("Control+a")
page.get_by_label('Receipt').press("Control+c")""")
    await driver.launch(("mousepad", str(path)), path.name)
    await driver.send("\n".join([write("order "), key("ctrl", "v"), key("ctrl", "s")]))


async def pdf_button(driver):
    # The packaged Calc toolbar on this Ubuntu image has a red PDF glyph next to Save.
    # Only use the fixed-layout fallback after seeing the glyph in a requested frame.
    deadline = time.monotonic() + 8
    while True:
        _, screen = await driver.send("view(0)", image=True)
        icon = screen.convert("RGB").crop((149, 86, 175, 113))
        red = sum(r > 145 and r - g > 65 and r - b > 65 for r, g, b in icon.getdata())
        if red >= 4:
            return 162, 99
        if time.monotonic() >= deadline:
            raise TimeoutError("Calc toolbar not ready")
        await asyncio.sleep(.12)


async def office(driver, path, items):
    await driver.launch(("libreoffice", "--calc", str(path)), path.name)
    # Enter expressions, not precomputed totals. Tab between cells and Home after each row.
    rows = [["item", "qty", "rate", "cost"]]
    rows += [[item, qty, rate, f"=b{i}*c{i}"] for i, (item, qty, rate) in enumerate(items, 2)]
    rows += [["total", "", "", f"=sum(d2:d{len(items)+1})"]]
    # Calc can map its window before the workbook has finished opening.
    tree = await driver.send("log(ui(max_lines=250))")
    driver.lab.event("calc-initial", **classify(tree))
    if "Export Directly as PDF" not in tree:
        await pdf_button(driver)
    await driver.key("esc")
    await driver.key("ctrl", "home")
    for row in rows:
        await driver.focus(path.name)
        commands = []
        for i, cell in enumerate(row):
            if i:
                commands.append(key("tab"))
            if cell != "":
                commands.append(write(cell))
        await driver.send("\n".join([*commands, key("enter"), key("home")]))
    await driver.key("ctrl", "s")
    await until(lambda: path.stat().st_size > 2500)
    await driver.focus(path.name)
    driver.lab.event("sheet-saved")
    grade.cells(grade.sheet(path), items)
    tree = await driver.send("log(ui(max_lines=250))")
    export = re.search(r'(?im)^.*export directly as pdf.*?\((\d+), (\d+)\)$', tree)
    driver.lab.event("toolbar", target=int(bool(export)), **classify(tree))
    if export:
        await driver.send(f"pyautogui.click({export[1]}, {export[2]})")
    else:
        x, y = await pdf_button(driver)
        await driver.send(f"pyautogui.click({x}, {y})")
    await driver.focus("export", timeout=6)
    driver.lab.event("pdf-dialog")
    await driver.send("\n".join([key("ctrl", "a"), paste(str(path.with_suffix(".pdf"))), key("enter")]))
    await until(lambda: path.with_suffix(".pdf").exists())


def calculator_value(lab, thread):
    # Replace any supplied clipboard text and request a new copy from the real calculator.
    # A claimed result, stale clipboard or another app must never earn credit.
    raw = subprocess.check_output([lab.cli, "_env"], env=dict(os.environ, AGENT_DESKTOP_ID=thread), timeout=10)
    env = dict(x.split(b"=", 1) for x in raw.split(b"\0") if x)
    pid = int(subprocess.check_output(["xdotool", "getactivewindow", "getwindowpid"], env=env, timeout=4))
    require(pid in pids(lab.observe(thread)) and Path(f"/proc/{pid}/exe").samefile("/usr/bin/galculator"),
            "calculator missing or obscured")
    subprocess.run(["xclip", "-selection", "clipboard"], input=b"ungraded", stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, check=True, env=env, timeout=4)
    subprocess.run(["xdotool", "key", "ctrl+c"], env=env, check=True, timeout=4)
    deadline = time.monotonic()+2
    while True:
        value = subprocess.check_output(["xclip", "-o", "-selection", "clipboard"], env=env,
                                        stderr=subprocess.DEVNULL, timeout=4, text=True)
        if value != "ungraded" or time.monotonic() > deadline:
            return value
        time.sleep(.04)


def inputs(task, seed, root):
    rng = random.Random(f"{task}-{seed}")
    number = rng.randint(100, 999)
    fields = dict(customer=f"Team {number}", contact=f"team{number}@example.invalid",
                  delivery=rng.choice(["Rail", "Sea"]), memo=f"Zürich {number} 東京", confirm="yes")
    items = [(f"kit{i}", rng.randint(2, 9), rng.randint(11, 49)) for i in range(1, 9)]
    lines = [f"Revisión {number} — 東京", "Zürich · λ · résumé"]
    lines += [f"line {i} stock {rng.randint(100, 999)} units" for i in range(1, 11)]
    path = root / ("ledger.ods" if task == "office" else "note.txt")
    if task == "office":
        fixtures.blank_sheet(path)
        allowed = {("libreoffice", "--calc", str(path))}
    elif task in ("unicode", "multi", "recovery"):
        path.touch()
        allowed = {("mousepad", str(path))}
    elif task == "calculator":
        allowed = {("galculator",)}
    else:
        allowed = set()
    return path, allowed, fields, items, lines, rng.randint(13, 45), rng.randint(11, 20)


async def case(lab, task, seed, site, player=None):
    lab.event(task, seed=seed)
    start = time.monotonic()
    thread = lab.new(task)
    root = HOME / thread
    root.mkdir()
    path, allowed, fields, items, lines, x, y = inputs(task, seed, root)
    url, records, receipt = site
    async with lab.connect(thread) as session:
        driver = Driver(lab, thread, session, allowed, url if task in ("form", "multi") else "")
        if player is not None:
            await player.drive(driver, task, path, fields, items, lines, x, y)
        elif task == "form":
            await fill(driver, fields)
        elif task == "multi":
            await multi(driver, fields, path)
        elif task == "calculator":
            await calc(driver, x, y)
        elif task in ("unicode", "recovery"):
            await edit(driver, path, lines, task == "recovery")
        elif task == "office":
            await office(driver, path, items)
        else:
            raise ValueError(task)
        done = elapsed(start)
        verify_desktop(lab.release, thread, chrome=bool(driver.url))
        if driver.url:
            grade.submitted(records, fields)
            grade.reject(grade.submitted, records + records, fields)
            grade.reject(grade.submitted, [dict(records[0], delivery=["Bus"])], fields)
        if task == "calculator":
            result = calculator_value(lab, thread)
            grade.calculator(result, x, y)
            grade.reject(grade.calculator, str(x*y + 1), x, y)
        if task in ("unicode", "multi", "recovery"):
            expected = "order " + receipt if task == "multi" else "\n".join(lines)
            await until(lambda: path.stat().st_size > 0)
            grade.note(path, expected)
            incomplete = root / "truncated.txt"
            incomplete.write_text(expected[:-1] + "\n")
            grade.reject(grade.note, incomplete, expected)
        if task == "office":
            rows = grade.sheet(path)
            grade.cells(rows, items)
            words, image = grade.pdf(path.with_suffix(".pdf"), items)
            grade.challenge_office(rows, words, image, items)
    lab.stop(thread)
    if task in ("unicode", "multi", "recovery"):
        grade.note(path, expected)
    if task == "office":
        grade.cells(grade.sheet(path), items)
        grade.pdf(path.with_suffix(".pdf"), items)
    lab.event(task + "-ok", actions=driver.actions, calls=driver.calls, task_ms=done)
    return driver.actions


async def test(lab):
    errors = 0
    actions = 0
    seed = int(os.environ.get("VERIFY_SEED", "17"))
    repeats = int(os.environ.get("VERIFY_REPEATS", "1"))
    require(1 <= repeats <= 8, "bounded repeats")
    for variant in range(seed, seed + repeats):
        for task in TASKS:
            if os.environ.get("VERIFY_TASK", task) != task:
                continue
            with fixtures.form() as site:
                try:
                    actions += await case(lab, task, variant, site)
                except Exception as exc:
                    from lab import leaves
                    import traceback
                    for inner in leaves(exc):
                        for frame in traceback.extract_tb(inner.__traceback__):
                            if Path(frame.filename).is_relative_to(Path(__file__).parent):
                                print(f'File "{Path(frame.filename).name}", line {frame.lineno}, in {frame.name}')
                        print(type(inner).__name__ + ":")
                    # Only these tasks use synthetic documents, never login or handoff.
                    thread = lab.made[-1]
                    if is_active(thread) and not (RESULTS / f"{task}.png").exists():
                        shot = Path(lab.command(thread, "shot").split()[0])
                        if shot.stat().st_size <= 1024 * 1024:
                            shutil.copyfile(shot, RESULTS / f"{task}.png")
                    errors += 1
                    lab.event(task + "-failed", seed=variant)
                    lab.cleanup()
    lab.event("graded", failures=errors, actions=actions)
    require(not errors and actions > 0, "GUI task failures")
    if repeats >= 4 and not os.environ.get("VERIFY_TASK"):
        require(actions >= 2000, "too few graded actions")


if __name__ == "__main__":
    run_lab(test, "gui")

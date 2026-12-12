"""Manual evaluation only. Remote models receive the assignment and audited MCP observations."""
import asyncio
from decimal import Decimal
import json
from pathlib import Path
import sys
import time

from gui import TASKS, case
from lab import HOME, RESULTS, elapsed, leaves, require, run_lab
from tasks import fixtures, grade, policy
from report import ORIGINAL

GUIDE = """Use only this thread's python tool. Work in the GUI. Return a final response when done.
Each call accepts Python statements consisting only of these literal actions, with no imports,
loops, extra assignments, files, shell, other tools, or navigation outside the assignment.
Use log(windows()), log(ui(max_lines=250)), log(launch(...)) with exactly the provided arguments.
Check the foreground again when it changes. Use view(0) on demand for layout. Keep the assigned
window focused. Use pyautogui.write('ascii', interval=0.015), press('enter'), hotkey('ctrl','s'),
click(x,y) with the pyautogui. prefix, and paste_text('Unicode'). Use separate key presses for
operators. Galculator can miss repeated digits, so use interval=0.15 for its keypad.
After a multi-cell paste, check for a Text Import dialog before issuing another command.
Allowed shortcuts include Ctrl+a/c/v/s, Ctrl+Home/End, Shift+Home/End and Alt+Tab.
For the assigned form use page = browser(), page.goto(the exact URL), and
log(page.locator('body').aria_snapshot()). Only page.get_by_label(label) or
page.get_by_role(role,name=label) with fill, select_option, check, click, press or inner_text.
No OS shortcuts, interpreters, scripts, macros or other applications. If a call fails, read
the current state before trying to recover. Save the requested results and leave the apps open."""


def assignment(task, path, fields, items, lines, x, y, url):
    if task == "calculator":
        return f"Use launch('galculator') and multiply {x} by {y}. Leave the product displayed."
    if task == "office":
        return (f"Use launch('libreoffice','--calc',{str(path)!r}) on this blank workbook. Starting at A1, "
                f"enter the lowercase headers item, qty, rate, cost. Use these rows in order {items!r}. "
                "Column D must multiply B by C for each row. On the next row put total in A, leave B and C "
                "blank and use SUM of the costs in D. Save the workbook. Use Export Directly as PDF to save "
                f"one legible page to {path.with_suffix('.pdf')}.")
    editor = f"Use launch('mousepad',{str(path)!r}) on the supplied empty file."
    if task in ("unicode", "recovery"):
        draft = "First save only the first line followed by a line reading replace me. End that tool call. "
        if task == "recovery":
            draft += "The interpreter will be interrupted. Inspect the document and resume. "
        draft += "Replace the draft line. "
        return f"{editor} {draft}Save the following text exactly, one entry per line.\n" + "\n".join(lines)
    submit = f"Open {url} and submit the order once, confirming the checkbox. Use {fields!r}."
    if task == "multi":
        submit += f" Copy the receipt from the page. {editor} Save the word order, one space and the receipt ID."
    return submit


class ProviderStopped(Exception):
    pass


async def predict(socket, inputs, tool):
    reader, writer = await asyncio.open_unix_connection(socket)
    try:
        writer.write(json.dumps(dict(input=inputs, tool=tool)).encode() + b"\n")
        await writer.drain()
        result = json.loads(await asyncio.wait_for(reader.read(), 110))
    finally:
        writer.close()
        await writer.wait_closed()
    if "stop" in result:
        raise ProviderStopped(result["stop"])
    return result


class Player:
    def __init__(self, config):
        self.socket = config["socket"]
        self.metrics = dict(input_tokens=0, output_tokens=0, model_ms=0, tool_ms=0, calls=0,
                            retries=0, tool_errors=0, model_requests=0, actions=0, cost_upper_usd="0")

    async def drive(self, driver, task, path, fields, items, lines, x, y):
        prompt = assignment(task, path, fields, items, lines, x, y, driver.url)
        history = [dict(role="developer", content=GUIDE), dict(role="user", content=prompt)]
        descriptor, = (await driver.session.list_tools()).tools
        tool = dict(type="function", name="python", parameters=descriptor.inputSchema,
                    description=descriptor.description, strict=True)
        require(descriptor.name == "python", "unexpected tool")
        saved_draft = False
        previous = None
        m = self.metrics
        for _ in range(60):
            start = time.monotonic()
            m["model_requests"] += 1
            try:
                reply = await predict(self.socket, history, tool)
            except (OSError, ValueError, asyncio.CancelledError) as exc:
                raise ProviderStopped("provider") from exc
            finally:
                m["model_ms"] += elapsed(start)
            for key in ("input_tokens", "output_tokens"):
                m[key] += reply[key]
            m["cost_upper_usd"] = str(Decimal(m["cost_upper_usd"]) + Decimal(reply["cost_upper_usd"]))
            call = reply["call"]
            if not call:
                if task in ("unicode", "recovery") and not saved_draft:
                    raise grade.Wrong("required saved draft missing")
                return
            args = json.loads(call["arguments"])
            if call["name"] != "python" or not isinstance(args, dict) or set(args) != {"code"}:
                raise policy.Bypass()
            code = args["code"]
            count = policy.audit(code, driver.launches, driver.url)
            if code == previous:
                m["retries"] += 1
            previous = code
            # Stateless requests replay only the public function invocation.
            history.append({k: call[k] for k in ("type", "name", "call_id", "arguments")})
            m["calls"] += 1
            start = time.monotonic()
            try:
                result = await driver.session.call_tool("python", {"code": code})
            finally:
                m["tool_ms"] += elapsed(start)
            m["tool_errors"] += int(bool(result.isError))
            m["actions"] += count
            driver.calls, driver.actions = m["calls"], m["actions"]
            out = [dict(type="input_text", text="Tool error" if result.isError else "Completed")]
            for value in result.content:
                if value.type == "text":
                    out.append(dict(type="input_text", text=value.text[:12000]))
                elif value.type == "image" and len(value.data) < 1400000:
                    out.append(dict(type="input_image", image_url="data:image/png;base64," + value.data))
                else:
                    raise policy.Bypass()
            if task in ("unicode", "recovery") and not saved_draft:
                saved_draft = path.read_text().splitlines() == [lines[0], "replace me"]
                if task == "recovery" and saved_draft:
                    await driver.interrupt()
                    out.append(dict(type="input_text", text="The worker was interrupted. Inspect the app and resume."))
            history.append(dict(type="function_call_output", call_id=call["call_id"], output=out))
        raise TimeoutError("call cap")


async def test(lab):
    config = json.loads((HOME / "evaluation.json").read_text())
    revision, arm, variant = sys.argv[2:5]
    seed = config["seed"] + int(variant)
    for task in TASKS:
        player = Player(config)
        start = time.monotonic()
        row = dict(revision=revision, arm=arm, variant=int(variant), task=task, success=False,
                   model=config["model"], effort="medium", cap_usd=config["cap"], input_rate=config["input_rate"],
                   output_rate=config["output_rate"], seed=seed)
        try:
            with fixtures.form() as site:
                async with asyncio.timeout(420):
                    await case(lab, task, seed, site, player=player)
            row["success"] = True
        except Exception as exc:
            errors = list(leaves(exc))
            row["failures"] = [type(e).__name__ for e in errors]
            stopped = next((e for e in errors if isinstance(e, ProviderStopped)), None)
            if stopped:
                row.update(unverified=True, stop="budget" if str(stopped) == "budget" else "provider")
                raise
            lab.cleanup()
        finally:
            row.update(player.metrics, elapsed_ms=elapsed(start))
            with (RESULTS / "agents.jsonl").open("a") as file:
                print(json.dumps(row), file=file)


def report(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    for variant in range(2):
        for task in TASKS:
            pair = [r for r in rows if r["variant"] == variant and r["task"] == task]
            require(len(pair) == 2 and {r["arm"] for r in pair} == {"A", "B"}, "missing paired session")
            require(pair[0]["seed"] == pair[1]["seed"], "unmatched variants")
    require(len(rows) == 4 * len(TASKS), "unexpected trial count")
    require(not any(r.get("unverified") for r in rows), "unfinished model evaluation")
    for variant in range(2):
        require(len({r["seed"] for r in rows if r["variant"] == variant}) == 1, "mixed variants")
    require(len({r["seed"] for r in rows}) == 2, "reused variants")
    for key in ("model", "effort", "input_rate", "output_rate", "cap_usd"):
        require(len({r[key] for r in rows}) == 1, "changed settings")
    require(sum(Decimal(r["cost_upper_usd"]) for r in rows) <= Decimal(rows[0]["cap_usd"]), "budget exceeded")
    require({r["revision"] for r in rows if r["arm"] == "A"} == {ORIGINAL}, "wrong baseline")
    candidate = {r["revision"] for r in rows if r["arm"] == "B"}
    require(len(candidate) == 1 and ORIGINAL not in candidate, "wrong candidate")
    for arm in ("A", "B"):
        trials = [r for r in rows if r["arm"] == arm]
        print(f"{arm} graded successes {sum(r['success'] for r in trials)}/{len(trials)}")
    require(all(r["success"] for r in rows), "one or more agent tasks failed")


if __name__ == "__main__":
    if sys.argv[1] == "--report":
        report(Path(sys.argv[2]))
    else:
        run_lab(test, "agents")

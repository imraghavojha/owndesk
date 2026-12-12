"""Interactive, text-only synthetic lab. This branch accepts reviewed GUI actions, never shell."""
import asyncio
import json
import os
import re
import sys
import time

from gui import TASKS, case
from lab import HOME, RESULTS, elapsed, leaves, require, run_lab, until
from tasks import fixtures, grade, policy

MAX_TURNS = 18
SEED = int(os.environ["VERIFY_SEED"])
LIVE = sys.argv[4] == "0"
ACTIONS = HOME / "input"
READS = HOME / "output"


def redact(reply, path, driver):
    # Only the visible text of this synthetic session is returned. No other
    # source of observations is available to the players, including on errors.
    text = reply.replace(str(path), "@doc@").replace(str(path.with_suffix('.pdf')), "@pdf@")
    text = text.replace(str(path.parent), "@folder@").replace(str(HOME), "~")
    if driver.url:
        text = text.replace(driver.url, "@url@")
    drop = r"(?i)(?:\b\w+://|password|vnc\.html|[?&]token=|authorization:|bearer |ghp_|github_pat_|BEGIN.*KEY)"
    return "\n".join(line for line in text.splitlines() if not re.search(drop, line))[:14000]


class Player:
    def __init__(self, task):
        self.finished = False
        self.pending = asyncio.Queue()
        self.response = asyncio.Queue()
        self.row = dict(revision=sys.argv[2], arm=sys.argv[3], live=LIVE, task=task, seed=SEED,
                        success=False, calls=0, actions=0, retries=0, errors=0, tool_ms=[], rounds=0, ui_timeouts=0, recovery_dialogs=0)

    async def drive(self, driver, task, path, fields, items, lines, x, y):
        saved = False
        last = None
        row = self.row
        while True:
            request = await self.pending.get()
            row["rounds"] += 1
            replies = []
            require(set(request) == {"calls", "done"} and type(request["done"]) is bool, "invalid request")
            require(type(request["calls"]) is list and len(request["calls"]) <= 12, "invalid calls")
            for original in request["calls"]:
                require(type(original) is str and "view(" not in original and "://" not in original, "text only")
                code = original.replace("@url@", driver.url).replace("@doc@", str(path))
                code = code.replace("@pdf@", str(path.with_suffix(".pdf")))
                driver.actions += policy.audit(code, driver.launches, driver.url)
                driver.calls += 1
                require(driver.calls <= 60 and driver.actions <= 1200, "action limit")
                row.update(calls=driver.calls, actions=driver.actions, retries=row["retries"] + int(code == last))
                last = code
                start = time.monotonic()
                async with asyncio.timeout(112):
                    reply = await driver.session.call_tool("python", {"code": code})
                row["tool_ms"].append(elapsed(start))
                require(all(x.type == "text" for x in reply.content), "non-text result")
                text = "Tool error. Read the window and controls." if reply.isError else redact(
                    "".join(x.text for x in reply.content), path, driver)
                row["errors"] += int(bool(reply.isError))
                row["ui_timeouts"] += int("The accessibility tree timed out." in text)
                row["recovery_dialogs"] += int("Document Recovery" in text)
                if task in ("unicode", "recovery") and not saved:
                    saved = path.read_text().splitlines() == [lines[0], "replace me"]
                    if saved and task == "recovery":
                        await driver.interrupt()
                        text += "\nThe worker was interrupted. Inspect the app and resume."
                replies.append(text or "Completed.")
                if reply.isError:
                    break
            if request["done"]:
                row["ui_timeouts"] += int("The accessibility tree timed out." in text)
                row["recovery_dialogs"] += int("Document Recovery" in text)
                if task in ("unicode", "recovery") and not saved:
                    raise grade.Wrong("no draft")
                return
            await self.response.put(replies)

    async def run(self, lab, task):
        start = time.monotonic()
        try:
            # A player can copy a receipt or type its visible value. Keep it
            # the same for the exact-call replay in this VM only.
            receipt = HOME / f"fixture-{task}"
            with fixtures.form(None if LIVE else receipt.read_text()) as site:
                if LIVE:
                    receipt.write_text(site[2])
                await case(lab, task, SEED, site, player=self)
            self.row["success"] = True
        except Exception as exc:
            self.row["failures"] = [type(e).__name__ for e in leaves(exc)]
        finally:
            self.row["elapsed_ms"] = elapsed(start)
            with (RESULTS / "players.jsonl").open("a") as f:
                print(json.dumps(self.row), file=f)
            self.finished = True
            # Never send the grade or a grader message to the agent.
            await self.response.put(None)


async def test(lab):
    os.environ["AGENT_DESKTOP_MAX"] = str(len(TASKS))
    players = {task: Player(task) for task in TASKS}
    jobs = [asyncio.create_task(p.run(lab, task)) for task, p in players.items()]
    for turn in range(1, MAX_TURNS+1):
        source = ACTIONS / f"{turn}.json"
        if LIVE:
            await until(source.is_file, timeout=600)
        else:
            await asyncio.sleep(1)
        require(0 < source.stat().st_size <= 64000, "packet size")
        packet = json.loads(source.read_bytes())
        require(set(packet) == {task for task, p in players.items() if not p.finished}, "missing action")
        for task, request in packet.items():
            await players[task].pending.put(request)
        result = {task: await players[task].response.get() for task in packet}
        last = all(p.finished for p in players.values())
        if LIVE:
            tmp = READS / "partial"
            tmp.write_text(json.dumps(dict(final=last, turn=turn, responses=result), ensure_ascii=False))
            tmp.replace(READS / source.name)
        if last:
            break
    else:
        raise TimeoutError("turn limit")
    await asyncio.gather(*jobs)
    require(all(p.row["success"] for p in players.values()), "some outcomes were incorrect")


if __name__ == "__main__":
    run_lab(test, "luna")

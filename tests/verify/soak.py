"""Repeat the same two profile identities, checking inputs and teardown after each cycle."""
import asyncio
from contextlib import AsyncExitStack
import fcntl
from pathlib import Path
import time

from isolation import COLORS, open_probe
from lab import HOME, elapsed, require, run_lab, until
from runtime import DATA, RUN, ctl, pids, token, verify_desktop, worker_pid


def released():
    # The allocation and prune files persist. Only ownership is exclusive.
    for name in ("agent-desktops.lock", "agent-desktop-displays.lock", "agent-desktop-prune.lock",
                 "agent-desktop-login.lock"):
        lock = RUN / name
        if lock.exists():
            with lock.open("rb") as fd:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    require(not ctl("list-jobs", "--no-legend", "agent-desktop@*.service"), "pending jobs")


def handles():
    return len(list(Path("/proc/self/fd").iterdir()))


def process_size(pid):
    root = Path(f"/proc/{pid}")
    pss = next(int(line.split()[1]) for line in (root / "smaps_rollup").read_text().splitlines()
               if line.startswith("Pss:"))
    return pss, len(list((root / "fd").iterdir()))


async def repeated_views(lab, session, group, i, length, browser):
    worker = worker_pid(group, lab.release)
    front = int(Path(f"/proc/{worker}/stat").read_text().rsplit(")", 1)[1].split()[1])
    expected = tuple(c ^ (255 if length % 2 else 0) for c in bytes.fromhex(COLORS[i]))
    for phase in (6, 32):
        for _ in range(phase):
            reply, frame = await lab.ask(session, "log(pyautogui.pixel(640,450) == screenshot().getpixel((640,450))); view(0)",
                                         image=True)
            require(reply == "True" and frame.getpixel((640, 450))[:3] == expected, "wrong live pixel")
        if phase == 6:
            before = [process_size(pid) for pid in (front, worker)]
    for index, pid in enumerate((front, worker)):
        initial, fds = before[index]
        final, live = process_size(pid)
        lab.event("mcp-memory", worker=index, browser=int(browser), start_kib=initial, end_kib=final,
                  start_fds=fds, end_fds=live, frames=38)
        # Allow allocator high-water marks. Retaining even one raw frame per four calls fails.
        require(live <= fds + 1 and final - initial < 4 * 1280 * 800 * 3 // 1024, "MCP resource growth")


async def exercise(lab, thread, session, i, cycle, path):
    if cycle % 4 == 0:
        result = await lab.ask(session, f"""page = browser()
page.goto('data:text/html,<title>cycle-{i}</title><input autofocus>')
page.locator('input').focus()
paste_text('Zürich 東京 {i}')
log(page.locator('input').input_value())""")
        require(result == f"Zürich 東京 {i}", "lost first paste")
    await open_probe(lab, session, path, COLORS[i])
    verify_desktop(lab.release, thread, chrome=cycle % 4 == 0)
    # One complete inventory per restart. Verify every typed character outside the worker.
    expected = " ".join(f"box{i}{n} row{cycle} qty{3*n+1}" for n in range(8))
    await lab.ask(session, f"pyautogui.write({expected!r}, interval=.008)")
    await until(lambda: path.read_text() == expected)
    if cycle % 3 == 0:
        await lab.ask(session, "pyautogui.keyDown('shift'); raise ValueError('intentional')", error=True)
    await lab.ask(session, "pyautogui.press('z')")
    await until(lambda: path.read_text() == expected + "z")
    if cycle % 4 == 0:
        require(await lab.ask(session, "log(page.title())") == f"cycle-{i}", "wrong browser")
    if cycle in (0, 11):
        await repeated_views(lab, session, lab.observe(thread), i, len(expected)+1, cycle == 0)
    return len(expected)+1


async def first_input(lab, thread, index, cycle):
    # Leave a second, editable app in front before launching a new Chrome.
    # The first input must reach the correct tab once, and never the old app.
    path = HOME / (thread + ".txt")
    value = f"新規 {index} · {cycle}"
    async with lab.connect(thread) as session:
        await open_probe(lab, session, path, COLORS[index])
        tick = time.monotonic()
        try:
            result = await lab.ask(session, f"""page = browser()
page.goto('data:text/html,<title>first-{index}</title><input autofocus>')
page.locator("input").focus()
paste_text({value!r})
log("exact-paste", page.locator("input").input_value() == {value!r})""")
        finally:
            require(path.read_text() == "", "input reached old window")
        # The worker appends window-change notices when Chrome opens over the
        # editor. Compare the exact DOM value before the reply is formatted.
        correct = result.partition("\n")[0] == "exact-paste True"
        lab.event("first-paste", cycle=cycle, index=index, correct=int(correct), duration=elapsed(tick),
                  notice=int("New or newly focused window:" in result))
        require(correct, "missing or duplicated first paste")
        verify_desktop(lab.release, thread, chrome=True)
    lab.stop(thread)


async def test(lab):
    ids = [lab.new("soak") for _ in range(2)]
    before = handles()
    total = 0
    for cycle in range(12):
        paths = [HOME / f"{thread}-{cycle}.txt" for thread in ids]
        async with AsyncExitStack() as stack:
            users = [await stack.enter_async_context(lab.connect(t)) for t in ids]
            total += sum(await asyncio.gather(*(exercise(lab, t, s, i, cycle, path)
                         for i, (t, s, path) in enumerate(zip(ids, users, paths)))))
            groups = [lab.observe(t) for t in ids]
            tracked = set.union(*(pids(g) for g in groups))
            if cycle % 3 == 0:
                lab.command(ids[0], "handoff", "synthetic")
                lab.command(ids[0], "release")
            if cycle % 3 == 1:
                first = lab.command(ids[1], "record", "start")
                require(lab.command(ids[1], "record", "stop") == first, "invalid MP4")
        for thread in ids[::(-1 if cycle % 2 else 1)]:
            lab.stop(thread)
            require(not (DATA / token(thread) / "chrome/SingletonLock").is_symlink(), "profile still locked")
        await until(lambda: not any(Path(f"/proc/{pid}").exists() for pid in tracked))
        released()
        lab.cleanup()
        lab.event("cycle-ok", cycle=cycle, keys=total, fds=handles(), tracked=len(tracked))
    for cycle in range(6):
        await asyncio.gather(*(first_input(lab, lab.new("first"), i, cycle) for i in range(2)))
        released()
    require(total >= 2000 and handles() <= before + 2, "leak or insufficient exercise")


if __name__ == "__main__":
    run_lab(test, "soak")

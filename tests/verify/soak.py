"""Repeat the same two profile identities, checking inputs and teardown after each cycle."""
import asyncio
from contextlib import AsyncExitStack
import fcntl
from pathlib import Path

from isolation import COLORS, open_probe
from lab import HOME, require, run_lab, until
from runtime import DATA, RUN, ctl, pids, token, verify_desktop


def released():
    # The allocation and prune files persist. Only ownership is exclusive.
    for name in ("agent-desktops.lock", "agent-desktop-displays.lock", "agent-desktop-prune.lock"):
        lock = RUN / name
        if lock.exists():
            with lock.open("rb") as fd:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    require(not ctl("list-jobs", "--no-legend", "agent-desktop@*.service"), "pending jobs")


def handles():
    return len(list(Path("/proc/self/fd").iterdir()))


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
    return len(expected)+1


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
    require(total >= 2000 and handles() <= before + 2, "leak or insufficient exercise")


if __name__ == "__main__":
    run_lab(test, "soak")

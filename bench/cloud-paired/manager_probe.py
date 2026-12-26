"""Installed Openbox acceptance probe on a reserved, unseeded desktop."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from click_replay import Desktop, private_desktop, ROOT
from metrics import Failure, require


def worker(desk):
    response = desk.python("import os; log(os.getpid(), os.getppid())", "pid")
    pid, parent = map(int, response.splitlines()[-1].split())
    group = Path(f"/proc/{pid}/cgroup").read_text().strip()
    factory = Path(f"/proc/{parent}/cgroup").read_text().strip()
    require(group.endswith(f"/agent-desktop@{desk.desk}.service"), "wrong-service")
    require(factory.endswith(f"/owndesk-workers-{ROOT.resolve().name}.service"), "cold-worker")
    return pid


def check():
    with private_desktop() as (test, desk, _):
        launcher = int((test.folder / "manager").read_text())
        require(Path(f"/proc/{launcher}/cgroup").read_text().strip().endswith(
            f"/agent-desktop@{desk.desk}.service"), "wrong-launcher")
        first = worker(desk)
        desk.python("marker = 'one'", "seed")
        other = Desktop("box", test.key, 1, [])
        other.env = dict(test.env, OWNDESK_CALL_SECONDS="2")
        try:
            other.start()
            other.screen()
            second = worker(other)
            require(first != second, "shared-process")
            other.python("assert 'marker' not in globals(); marker = 'two'", "isolated")
            desk.python("assert marker == 'one'", "preserved")
            try:
                other.python("time.sleep(10)", "timeout")
            except Failure as error:
                require(str(error).startswith("mcp:"), "unexpected-timeout")
            else:
                raise Failure("missing-timeout")
            require(not Path(f"/proc/{second}").exists(), "old-worker-live")
            other.python("assert 'marker' not in globals()", "fresh")
            require(worker(other) not in (first, second), "worker-not-replaced")
            desk.python("assert marker == 'one'", "survivor")
            require(worker(desk) == first, "other-client-reset")
        finally:
            if other.proc:
                other.proc.stdin.close()
                require(other.proc.wait(timeout=10) == 0, "second-disconnect")
                other.proc.stdout.close()
    return dict(release=ROOT.resolve().name, launcher=True, workers=True,
                separate_variables=True, timeout_reaped=True, recovery=True, sibling=True)


if __name__ == "__main__":
    print(json.dumps(check()))

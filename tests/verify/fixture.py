"""Differentially test the Bash allocator with real files and locks and a stub user manager."""
from contextlib import contextmanager, ExitStack
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from model import THREADS, TOKENS

# Mutate only the copy under TemporaryDirectory. Require an exact source match and a specific mismatch.
MUTANTS = {
    "overbook": ("bin/agent-desktop", "${#occupied[@]} < cap", "${#occupied[@]} <= cap",
                 "0start 0attach 1start 1attach 2wait"),
    "take-connected": ("lib/session", 'flock -xn "$client_lock" || exit 0', ":",
                       "2attach 0start 0attach +61 1start 2start"),
    "forget-disconnected-human": ("lib/session", "desktop_stopping || handoff_pending",
                                  "desktop_stopping || handoff_active",
                                  "0start 0take 0disconnect +1800 1start 0reap"),
    "accept-stale": ("bin/agent-desktop", '|| $current_lease == "$expected"', "|| 1 == 1",
                     "1start 1stop 1start 1stale"),
    "reap-batch": ("lib/session", "flock $patience 9 || exit 0", ":",
                   "2start 2begin +1800 2reap"),
}

STUB = '''
manager_runtime=$fixture
desktop_state=$fixture/state
desktop_data=$fixture/data
date() { echo "$epoch"; }
touch() { command touch -d "@$epoch" "$@"; }
userctl() {
    local name=${!#} file=$fixture/units/${!#} status=inactive entry
    [[ ! -e $file ]] || status=active
    case $1 in
        list-jobs) : ;;
        list-units)
            for entry in "$fixture"/units/agent-desktop@*.service; do
                if [[ -f $entry ]]; then echo "${entry##*/}"; fi
            done ;;
        is-active) [[ $status == active ]] ;;
        start)
            mkdir -p -- "$runtime"
            printf ':%s\\nunix:path=/unused\\n' "$display_num" > "$runtime/display"
            echo fixture > "$runtime/Xauthority"
            echo "$serial" > "$file" ;;
        show)
            if [[ $* == *'-p Id '* ]]; then
                printf 'Id=%s\\n' "$unit"
                userctl show -p ActiveState -p Job "$unit"
                printf '\\nId=%s\\n' "$handoff_unit"
                userctl show -p ActiveState -p Job "$handoff_unit"
            elif [[ $* == *'-p Job'* ]]; then
                printf 'ActiveState=%s\\nJob=\\nInvocationID=fixed\\n' "$status"
            elif [[ $* == *'-p InvocationID'* ]]; then echo fixed
            else echo "$status"; fi ;;
        stop)
            rm -f -- "$file"
            if [[ $name == agent-desktop@* ]]; then
                rm -f -- "$fixture/units/$handoff_unit"
                rm -rf -- "$runtime"
            fi ;;
        *) return 1 ;;
    esac
}
'''

TAKE = '''
start_handoff() {
    printf '%032x\\n' "$serial" > "$runtime/last-handoff"
    echo active > "$fixture/units/$handoff_unit"
}
'''


@contextmanager
def fixture(fault):
    with TemporaryDirectory() as temp, ExitStack() as stack:
        root = Path(temp)
        source = Path(__file__).resolve().parents[2]
        for name in ("bin", "lib", "units"):
            (root / name).mkdir()
        for name in ("bin/agent-desktop", "lib/common.sh", "lib/handoff.sh", "lib/session"):
            shutil.copy(source / name, root / name)
        if fault:
            name, before, after, _ = MUTANTS[fault]
            path = root / name
            code = path.read_text()
            assert code.count(before) == 1, f"stale mutation: {fault}"
            path.write_text(code.replace(before, after))
        for name, text in (("common.sh", STUB), ("handoff.sh", TAKE)):
            with (root / "lib" / name).open("a") as stream:
                stream.write("\n" + text)
        yield Driver(root, stack)


class Driver:
    def __init__(self, root, stack):
        self.root, self.stack = root, stack
        self.handles = {}
        self.serial = 0
        self.invocations = {}

    def lock(self, i, kind):
        key = i, kind
        if key not in self.handles:
            path = self.root / "state" / TOKENS[i] / f"{kind}.lock"
            path.parent.mkdir(parents=True, exist_ok=True)
            handle = self.stack.enter_context(path.open("a"))
            mode = fcntl.LOCK_SH if kind == "client" else fcntl.LOCK_EX
            fcntl.flock(handle, mode | fcntl.LOCK_NB)
            self.handles[key] = handle

    def unlock(self, i, kind):
        if handle := self.handles.pop((i, kind), None):
            handle.close()

    def step(self, event, outcome, pool):
        if outcome in ("clock", "noop", "expired"):
            return
        i, action = int(event[0]), event[1:]
        self.serial += 1
        root = self.root
        lease = root / f"agent-desktop-{TOKENS[i]}" / "lease"
        env = dict(HOME=str(root), PATH="/usr/bin:/bin", fixture=str(root),
                   epoch=str(pool.now), serial=str(self.serial), display_num=str(20+i),
                   AGENT_DESKTOP_ID=THREADS[i], AGENT_DESKTOP_MAX="2")
        args, status = [], 0
        if action == "attach":
            self.lock(i, "client")
        elif action == "detach":
            self.unlock(i, "client")
        elif action in ("finish", "timeout"):
            self.unlock(i, "batch")
            if action == "finish":
                os.utime(lease, (pool.now, pool.now))
        elif action == "disconnect":
            (root / f"units/agent-desktop-handoff@{TOKENS[i]}.service").unlink(missing_ok=True)
        elif action in ("begin", "stale"):
            info = lease.stat()
            env["AGENT_DESKTOP_EXPECTED_LEASE"] = f"{info.st_dev}:{info.st_ino}" if action == "begin" else "0:0"
            env["AGENT_DESKTOP_EXPECTED_DISPLAY"] = f":{20+i}"
            args = ["_guard"]
            status = {"rejected": 4, "blocked": 3}.get(outcome, 0)
        elif action == "reap":
            args = ["_reap", "--only", TOKENS[i]]
        elif action in ("wait", "poll", "start"):
            # One poll of the actual allocator. Blocking waits are exercised in lifecycle.sh and installed tests.
            args = ["start"] if action == "start" else ["start", "--wait", "0"]
            status = {"queued": 124, "full": 1}.get(outcome, 0)
        else:
            args = ["handoff" if action == "take" else action]
        if args:
            result = subprocess.run([root / "bin/agent-desktop", *args], env=env, capture_output=True, timeout=10)
            assert result.returncode == status, f"mismatch {action}: expected {status}, got {result.returncode}"
        if outcome == "running":
            self.lock(i, "batch")
        if outcome == "new":
            self.invocations[i] = str(self.serial)
        for n, token in enumerate(TOKENS):
            service = root / f"units/agent-desktop@{token}.service"
            file = root / f"agent-desktop-{token}" / "lease"
            assert service.is_file() == file.exists() == (n in pool.live), f"mismatch {action}: occupancy"
            if n in pool.live:
                assert service.read_text().strip() == self.invocations[n], "mismatch generation"
                assert int(file.stat().st_mtime) == pool.live[n].lease, f"mismatch {action}: lease"

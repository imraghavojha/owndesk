"""Installed acceptance only, on ubuntu.sh's disposable odverify guest."""
import ctypes
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import select
import shutil
import statistics
import subprocess
import sys
import time

HOME = Path.home()
RUN = Path("/run/user") / str(os.getuid())
PREFIX = HOME / ".local/lib/owndesk"
CLI = PREFIX / "current/bin/agent-desktop"
DATA = HOME / ".local/share/agent-desktop"
STATE = HOME / ".local/state/agent-desktop"
CANARY = "synthetic-private-label"
HOST = "od-pilot"
PHASES = {"prefix", "lock", "selector", "integrity", "unit", "session"}
assert (__debug__ and HOME == Path("/home/odverify") and os.getuid() > 0
        and (HOME / ".config/systemd/user/verify.service").is_file() and (HOME / ".ssh/key.pub").is_file())


def token(thread):
    return sha256(thread.encode()).hexdigest()[:12]


def invoke(*args, env=None, timeout=90):
    return subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL, env=env,
                          timeout=timeout, text=True)


def check(*args, timeout=90):
    proc = invoke(CLI, *args, timeout=timeout)
    assert all(word not in proc.stdout + proc.stderr for word in (CANARY, str(HOME), token(CANARY)))
    data = json.loads(proc.stdout)
    if not data["ok"]:
        # Never emit data or diagnostics from ssh, desktop processes or the journal.
        for item in data.get("checks", []):
            if item["status"] == "fail" and item["id"] in {
                "smoke.desktop", "smoke.reserve", "smoke.cleanup", "smoke.mcp", "smoke.install",
                "network.ssh", "systemd.user", "systemd.reaper", "release.current", "mcp.python"
            }:
                print("Failed check", item["id"], flush=True)
                if item["id"] == "smoke.install" and item.get("detail") in PHASES:
                    print("Installation phase", item["detail"], flush=True)
                if item["id"] == "network.ssh" and item.get("detail") in {
                    "timeout", "unavailable", "auth", "refused", "offline", "dns",
                    "host_key", "transport", "invalid", "remote"
                }:
                    print("SSH category", item["detail"], flush=True)
        raise AssertionError("unsuccessful probe")
    assert proc.returncode == 0
    return data


def plain_ssh():
    assert "SSH_CONNECTION" in os.environ
    assert f"/user@{os.getuid()}.service/" not in Path("/proc/self/cgroup").read_text()
    project = HOME / "project space ' literal"
    project.mkdir()
    key = "literal ${USER}"
    result = invoke(CLI, "scope", "--new", "--cwd", project, "--", "python3", "-ISc", """
import os, sys
assert f"/user@{os.getuid()}.service/" in open("/proc/self/cgroup").read()
assert os.getcwd() == sys.argv[1] and sys.argv[2] == "literal ${USER}"
assert os.environ["T3CODE_THREAD_ID"] and "DISPLAY" not in os.environ
print("scoped")
sys.exit(17)
""", project, key)
    assert result.returncode == 17 and result.stdout == "scoped\n"
    print("PASS plain-ssh-scope", flush=True)
    # Watch a synthetic seed for access. Never supply the smoke test any sign-in.
    login = DATA / token("owndesk-login")
    assert not login.exists()
    chrome = login / "chrome"
    chrome.mkdir(parents=True)
    (chrome / "synthetic").write_text(CANARY)
    libc = ctypes.CDLL(None)
    watch = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    assert watch >= 0 and libc.inotify_add_watch(watch, os.fsencode(chrome), 0x21) >= 0  # OPEN | ACCESS
    roots = (DATA, STATE, HOME / "Downloads/owndesk")
    before = [set(root.glob("*")) for root in roots]
    try:
        result = check("smoke", "--json", timeout=180)
        assert [item["id"] for item in result["checks"]] == ["smoke.desktop", "smoke.mcp", "smoke.cleanup"]
        assert not select.select([watch], [], [], 0)[0]
        assert before == [set(root.glob("*")) for root in roots]
    finally:
        os.close(watch)
        shutil.rmtree(login)
    print("PASS plain-ssh-unseeded-mcp", flush=True)


def dormant_client():
    release = (PREFIX / "current").resolve()
    with subprocess.Popen([release / "mcp/.venv/bin/python", "-Bu", release / "mcp/server.py"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env=dict(os.environ, T3CODE_THREAD_ID="cold-pilot")) as client:
        try:
            client.stdin.write(b'{"jsonrpc":"2.0","method":"ping","id":1}\n')
            client.stdin.flush()
            assert select.select([client.stdout], [], [], 5)[0]
            assert json.loads(client.stdout.readline())["result"] == {}
            assert not (STATE / token("cold-pilot")).exists()
            fd = os.open(release, os.O_DIRECTORY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                raise AssertionError("unprotected dormant supervisor")
            finally:
                os.close(fd)
        finally:
            client.stdin.close()
            assert client.wait(timeout=5) == 0
    print("PASS dormant-release-pin", flush=True)


def observe():
    first = dict(os.environ, AGENT_DESKTOP_ID=CANARY)
    second = dict(os.environ, AGENT_DESKTOP_ID="queued-canary", AGENT_DESKTOP_EVICT_SECONDS="1800")
    folder = RUN / ("agent-desktop-" + token(CANARY))
    lease = folder / "lease"
    config = HOME / ".config/agent-desktop/config"
    config.parent.mkdir(exist_ok=True)
    with config.open("x") as f:
        f.write("MAX_DESKTOPS=1\n")
    waiter = None
    try:
        assert invoke(CLI, "start", env=first).returncode == 0
        assert invoke(CLI, "shell", "--cwd", HOME / "src", "--", "bash", "-c", """
            set -eu
            [[ $PWD == "$HOME/src" && $T3CODE_THREAD_ID == "$AGENT_DESKTOP_ID" ]]
            xdpyinfo >/dev/null
            gdbus call --session --dest org.freedesktop.DBus --object-path / \\
                --method org.freedesktop.DBus.GetId >/dev/null
        """, env=first).returncode == 0
        waiter = subprocess.Popen([CLI, "start", "--wait", "60"], env=second,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert select.select([waiter.stderr], [], [], 5)[0]
        notice = waiter.stderr.readline()
        assert b"Waiting for a desktop slot" in notice and CANARY.encode() not in notice
        stamp = lease.stat().st_mtime_ns
        assert check("doctor", "--report")["redacted"]
        samples = []
        for remote in (False, True):
            start_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            for _ in range(5):
                started = time.monotonic()
                result = check("monitor", "--json", *(["--ssh", HOST] if remote else []))
                samples.append((time.monotonic() - started) * 1000)
                assert result["queue"]["capacity"] == result["queue"]["waiting"] == 1
                row, = result["desktops"]
                assert row["ready"] and row["lease_age_s"] is not None and row["memory_mib"] > 0
                assert result["resources"]["pool_memory_mib"] > 0 and lease.stat().st_mtime_ns == stamp
            end_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu = (end_usage.ru_utime + end_usage.ru_stime - start_usage.ru_utime - start_usage.ru_stime) * 200
            print(f"SAFE monitor remote={int(remote)} median_ms={statistics.median(samples):.1f} "
                  f"max_ms={max(samples):.1f} caller_cpu_ms={cpu:.1f}", flush=True)
            samples.clear()
        assert invoke(CLI, "stop", env=first).returncode == 0
        assert waiter.wait(timeout=60) == 0
        idle = RUN / ("agent-desktop-" + token("queued-canary")) / "lease"
        os.utime(idle, (1, 1))
        assert invoke(CLI, "_reap", "--only", token("queued-canary")).returncode == 0
        assert not idle.exists() and not check("monitor", "--json")["desktops"]
        print("PASS queue-lease-idle", flush=True)
    finally:
        if waiter and waiter.poll() is None:
            waiter.terminate()
            waiter.wait(timeout=8)
        for env in (first, second):
            invoke(CLI, "stop", env=env)
        config.unlink()


def main():
    known = HOME / ".ssh/known_hosts"
    before = known.stat().st_mtime_ns
    check("network", "--dns", "localhost", "--ssh", HOST, "--json")
    login = invoke("ssh", "-nT", HOST, 'exec python3 -IB "$HOME/src/tests/verify/unattended.py" inner', timeout=210)
    for line in login.stdout.splitlines():
        if line in {"Installation phase " + p for p in PHASES} or line in (
                "PASS plain-ssh-scope", "PASS plain-ssh-unseeded-mcp") or line in {
                "Failed check smoke." + s for s in ("desktop", "reserve", "cleanup", "mcp", "install")}:
            print(line, flush=True)
    if login.returncode:
        import re
        for line in re.findall(r'File "[^"]*/unattended.py", line (\d+)', login.stderr):
            print("SSH test location", line, flush=True)
        raise AssertionError("plain SSH pilot failed")
    dormant_client()
    observe()
    assert known.stat().st_mtime_ns == before
    assert invoke(CLI, "gc", "--days", "0", "--apply", "--json").returncode == 0
    assert invoke(HOME / "src/install.sh", "--verify").returncode == 0
    print("PASS unattended", flush=True)


if sys.argv[1:] == ["inner"]:
    plain_ssh()
else:
    main()

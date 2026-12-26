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
import traceback

HOME = Path.home()
RUN = Path("/run/user") / str(os.getuid())
PREFIX = HOME / ".local/lib/owndesk"
CLI = PREFIX / "current/bin/agent-desktop"
DATA = HOME / ".local/share/agent-desktop"
STATE = HOME / ".local/state/agent-desktop"
CANARY = "synthetic-private-label"
HOST = "od-pilot"
PHASES = {"prefix", "lock", "selector", "integrity", "unit", "session"}
ERRORS = {"timeout", "unavailable", "auth", "refused", "offline", "dns", "host_key",
          "transport", "invalid", "remote", "manager"}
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
        if data.get("error") in ERRORS:
            print("Monitor category", data["error"], flush=True)
        for item in data.get("checks", []):
            if item["status"] == "fail" and item["id"] in {
                "smoke.desktop", "smoke.reserve", "smoke.cleanup", "smoke.mcp", "smoke.install",
                "network.ssh", "systemd.user", "systemd.runtime", "systemd.units", "systemd.reaper",
                "release.current", "mcp.python"
            }:
                print("Failed check", item["id"], flush=True)
                if item["id"] == "smoke.install" and item.get("detail") in PHASES:
                    print("Installation phase", item["detail"], flush=True)
                if item["id"] == "network.ssh" and item.get("detail") in ERRORS:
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
assert os.environ["T3CODE_THREAD_ID"] and "DISPLAY" not in os.environ and "SSH_PRIVATE_TEST" not in os.environ
print("scoped")
sys.exit(17)
""", project, key, env=dict(os.environ, DISPLAY="localhost:10", SSH_PRIVATE_TEST=CANARY))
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
    doctor = check("doctor", "--report")
    assert any(c["id"] == "systemd.delegated" and c["status"] == "warn" for c in doctor["checks"])
    print("PASS ssh-doctor", flush=True)


def dormant_client():
    # Use an identical, unselected copy at a longer valid Git abbreviation.
    # Neither selector nor a running desktop protects it. Run the real front.
    current = (PREFIX / "current").resolve()
    previous = (PREFIX / "rollback").resolve()
    revision = json.loads((current / ".complete").read_bytes())["commit"]
    release = PREFIX / revision
    assert current != release and previous != release and not release.exists()
    shutil.copytree(current, release, symlinks=True)

    def gc(*options):
        snapshot = check("gc", "--days", "0", "--json", *options)
        reasons = {r["release"]: r["reason"] for r in snapshot["releases"]}
        assert reasons[current.name] == "current" and reasons[previous.name] == "rollback"
        return reasons[release.name]

    assert gc("--dry-run") == "would-remove" and release.exists()
    with subprocess.Popen([release / "mcp/.venv/bin/python", "-Bu", release / "mcp/server.py"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env=dict(os.environ, T3CODE_THREAD_ID="cold-pilot")) as client:
        try:
            client.stdin.write(b'{"jsonrpc":"2.0","method":"ping","id":1}\n')
            client.stdin.flush()
            assert select.select([client.stdout], [], [], 5)[0]
            assert json.loads(client.stdout.readline())["result"] == {}
            assert not (STATE / token("cold-pilot")).exists()
            assert gc("--apply") == "busy" and release.exists()
            client.stdin.write(b'{"jsonrpc":"2.0","method":"ping","id":2}\n')
            client.stdin.flush()
            assert select.select([client.stdout], [], [], 5)[0]
            assert json.loads(client.stdout.readline())["id"] == 2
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
    assert gc("--apply") == "removed" and not release.exists()
    print("PASS dormant-release-pin", flush=True)


def reject_changed_key():
    path = HOME / ".ssh/mismatch"
    before = path.stat().st_mtime_ns
    for mode in ("network", "monitor"):
        result = invoke(CLI, mode, "--ssh", "od-mismatch", "--json", timeout=15)
        assert result.returncode == 1 and not result.stderr
        assert all(word not in result.stdout for word in (str(HOME), "od-mismatch", "127.0.0.1", "SHA256:"))
        data = json.loads(result.stdout)
        if mode == "monitor":
            assert data["error"] == "host_key"
        else:
            assert data["checks"][-1]["detail"] == "host_key"
        assert path.stat().st_mtime_ns == before
    print("PASS changed-host-key", flush=True)


def failed_service():
    # Replace the start command only on a never-used synthetic instance. No
    # worker or profile, just an actual manager result and private log text.
    name = "agent-desktop@" + token("od-verify-failure") + ".service"
    override = HOME / ".config/systemd/user" / (name + ".d")
    config = override / "fail.conf"
    ctl = ("systemctl", "--user")
    override.mkdir()
    try:
        with config.open("x") as f:
            f.write(f"""[Service]
ExecStart=
ExecStart=/bin/sh -c 'echo {CANARY} >&2; exit 1'
ExecStop=
ExecStopPost=
""")
        assert invoke(*ctl, "daemon-reload").returncode == 0
        assert invoke(*ctl, "start", name).returncode
        assert invoke(*ctl, "is-failed", name).returncode == 0
        for _ in range(10):
            data = check("monitor", "--json")
            assert data["failed_units"] >= 1
            if any(r["result"] in ("exit-code", "failed") for r in data["recent_failures"] or ()):
                break
            time.sleep(.2)
        else:
            raise AssertionError("missing structured unit failure")
        remote = check("monitor", "--ssh", HOST, "--json")
        assert remote["failed_units"] >= 1 and remote["recent_failures"]
    finally:
        invoke(*ctl, "reset-failed", name)
        config.unlink(missing_ok=True)
        override.rmdir()
        assert invoke(*ctl, "daemon-reload").returncode == 0
    print("PASS real-journal-failure", flush=True)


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
            "$1" shell -- xdpyinfo >/dev/null
            if AGENT_DESKTOP_LEASE_ID=0:0 "$1" shell -- true; then exit 1; fi
            if DBUS_SESSION_BUS_ADDRESS=unix:path=/stale "$1" shell -- true; then exit 1; fi
        """, "nested", CLI, env=first).returncode == 0
        waiter = subprocess.Popen([CLI, "start", "--wait", "60"], env=second,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert select.select([waiter.stderr], [], [], 5)[0]
        notice = waiter.stderr.readline()
        assert b"Waiting for a desktop slot" in notice and CANARY.encode() not in notice
        stamp = lease.stat().st_mtime_ns
        assert check("doctor", "--report")["redacted"]
        # Refuse synthetic admission without evicting or extending the live desktop.
        roots = DATA, STATE, HOME / "Downloads/owndesk"
        before = [set(root.iterdir()) for root in roots]
        full = invoke(CLI, "smoke", "--json")
        assert full.returncode == 1 and not full.stderr and CANARY not in full.stdout
        rejected = json.loads(full.stdout)
        assert [(c["id"], c["status"]) for c in rejected["checks"]] == [
            ("smoke.desktop", "fail"), ("smoke.cleanup", "ok")]
        assert [set(root.iterdir()) for root in roots] == before and lease.stat().st_mtime_ns == stamp
        print("PASS full-pool-smoke", flush=True)
        samples = []
        for remote in (False, True):
            start_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            for _ in range(5):
                started = time.monotonic()
                result = check("monitor", "--json", *(["--ssh", HOST] if remote else []))
                samples.append((time.monotonic() - started) * 1000)
                assert result["queue"]["capacity"] == 1
                assert result["queue"]["waiting"] == 1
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
        assert invoke(CLI, "shell", "--", "true", env=second).returncode != 0
        assert not idle.exists() and not check("monitor", "--json")["desktops"]
        print("PASS queue-lease-idle", flush=True)
    finally:
        if waiter and waiter.poll() is None:
            waiter.terminate()
            waiter.wait(timeout=8)
        for env in (first, second):
            invoke(CLI, "stop", env=env)
        config.unlink()


def ssh_login():
    login = invoke("ssh", "-nT", HOST, 'exec python3 -IB "$HOME/src/tests/verify/unattended.py" inner', timeout=210)
    for line in login.stdout.splitlines():
        if line in {"Installation phase " + p for p in PHASES} or line in (
                "PASS plain-ssh-scope", "PASS plain-ssh-unseeded-mcp", "PASS ssh-doctor") or line in {
                "Failed check smoke." + s for s in ("desktop", "reserve", "cleanup", "mcp", "install")} or line in {
                "Failed check systemd." + s for s in ("user", "runtime", "units", "reaper")}:
            print(line, flush=True)
    if login.returncode:
        import re
        for line in re.findall(r'File "[^"]*/unattended.py", line (\d+)', login.stderr):
            print("SSH test location", line, flush=True)
        raise AssertionError("plain SSH pilot failed")


def main():
    known = HOME / ".ssh/known_hosts"
    before = known.stat().st_mtime_ns
    check("network", "--dns", "localhost", "--ssh", HOST, "--json")
    failed = []
    for test in (ssh_login, dormant_client, observe, reject_changed_key, failed_service):
        try:
            test()
        except Exception as exc:
            lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
            print("FAIL", test.__name__, "lines", *lines, flush=True)
            failed.append(test.__name__)
    assert known.stat().st_mtime_ns == before
    assert invoke(CLI, "gc", "--days", "0", "--apply", "--json").returncode == 0
    assert invoke(HOME / "src/install.sh", "--verify").returncode == 0
    assert not failed, "unattended checks failed"
    print("PASS unattended", flush=True)


if sys.argv[1:] == ["inner"]:
    plain_ssh()
else:
    main()

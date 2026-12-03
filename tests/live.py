"""Call limits, restarts, eviction and saved sign-ins on an idle host with the installed release."""
import asyncio
import fcntl
import http.server
import os
import shutil
import subprocess
import sys
import threading
import time
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from protocol import call, client

release = Path(sys.argv[1])

server = release / "mcp/server.py"
CLI = release / "bin/agent-desktop"
STATE = Path.home() / ".local/state/agent-desktop"
DATA = Path.home() / ".local/share/agent-desktop"
RUN = Path(f"/run/user/{os.getuid()}")
made = []


def token(name):
    return sha256(name.encode()).hexdigest()[:12]


def new_id(label):
    name = f"owndesk-live-{label}-{uuid4().hex[:8]}"
    made.append(name)
    return name


def cli(name, *args, status=0, **extra):
    env = dict(os.environ, AGENT_DESKTOP_ID=name, **extra)
    env.pop("T3CODE_THREAD_ID", None)
    proc = subprocess.run([CLI, *args], env=env, capture_output=True, text=True, timeout=120)
    assert proc.returncode == status, (args, proc.returncode, proc.stdout, proc.stderr)
    return proc.stdout.strip(), proc.stderr.strip()


def active(name):
    unit = f"agent-desktop@{token(name)}.service"
    return subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0


def text(blocks):
    return "".join(b.text for b in blocks if b.type == "text")


def ok(message):
    print("PASS", message, flush=True)


class Cookie(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = (self.headers.get("Cookie") or "none").encode()
        self.send_response(200)
        if self.path == "/set":
            Cookie.was_set = True
            self.send_header("Set-Cookie", "owndesk_seed=yes; Max-Age=86400; Path=/")
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


async def worker_checks():
    a = new_id("a")
    lock_file = STATE / token(a) / "client.lock"
    async with client(server, a, OWNDESK_CALL_SECONDS="30") as s:
        out = text(await call(s, "x = 41; log(launch('galculator')); import os; log(os.getpid())"))
        assert "Galculator" in out, out
        assert "restarted" not in out
        with open(lock_file, "rb") as probe:
            try:
                fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                raise AssertionError("client.lock is free while connected")
            except BlockingIOError:
                pass
        ok("first call starts the desktop, launches an app, and holds client.lock")

        runtime = RUN / f"agent-desktop-{token(a)}"
        mode = oct((runtime / "vnc.sock").stat().st_mode & 0o777)
        listeners = subprocess.check_output(["ss", "-Hltnp"], text=True)
        assert mode == "0o600" and "Xtigervnc" not in listeners, (mode, listeners)
        described, _ = cli(a, "status")
        assert "VNC" not in described, described
        ok(f"VNC socket mode {mode}, no Xtigervnc TCP listener; status: {described.splitlines()[0]}")

        started = time.monotonic()
        out = text(await call(s, "import subprocess; subprocess.run(['sleep', '60'])", error=True))
        took = time.monotonic() - started
        assert "ran longer than 30 s" in out and took < 34, (out, took)
        out = text(await call(s, "log('x' in globals()); log(windows())"))
        assert out.startswith("False") and "Galculator" in out and "restarted" not in out, out
        ok(f"blocking call stopped after {took:.1f} s; variables reset; Galculator still open")

        out = text(await call(s, "page = browser(); page.goto('data:text/html,<title>live</title>hi'); log(page.title())"))
        assert "live" in out, out
        out = text(await call(s, "log(page.title())"))
        assert "live" in out
        out = text(await call(s, "other = page.context.new_page(); other.goto('data:text/html,<title>second</title>')\n"
                                 "page.close(); log(browser().title())"))
        assert "second" in out, out
        ok("browser() page persists across calls, and moves to an open tab when its own is closed")

        video, _ = cli(a, "record", "start")
        await call(s, "pyautogui.moveTo(300, 300, duration=1)")
        cli(a, "stop")
        assert not active(a)
        frames = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                          "stream=nb_frames", "-of", "csv=p=0", video], text=True)
        assert int(frames) > 0, frames
        for _ in range(10):  # The stop asked the recorder to finish, which prints the checked file.
            journal = subprocess.check_output(["journalctl", "--user", "--since", "-2min", "--no-pager", "-o", "cat"], text=True)
            if video in journal:
                break
            await asyncio.sleep(1)
        assert video in journal, "Stopping the desktop did not finish its recording."
        out = text(await call(s, "log(windows())"))
        assert out.startswith("The desktop was restarted."), out
        assert "Galculator" not in out and active(a)
        ok("after agent-desktop stop, the same session gets a fresh desktop: " + out.splitlines()[0])
    await asyncio.sleep(1)
    with open(lock_file, "rb") as probe:
        fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
    ok("client.lock is free after the session closes")
    return a


async def eviction_checks(parked):
    one = {"AGENT_DESKTOP_MAX": "1", "AGENT_DESKTOP_EVICT_SECONDS": "4"}
    b = new_id("b")
    assert active(parked)
    _, err = cli(b, "start", status=1, **one)
    assert "busy" in err, err
    ok("pool of 1 with a just-used parked desktop refuses: " + err.splitlines()[-1][:70])
    await asyncio.sleep(5)
    _, err = cli(b, "start", **one)
    assert "Stopping unused desktop" in err and not active(parked) and active(b), err
    ok("after the grace period a parked desktop is evicted: " + err.splitlines()[0][:90])

    c = new_id("c")
    async with client(server, b) as s:
        await call(s, "log(1)")
        await asyncio.sleep(5)
        _, err = cli(c, "start", status=1, **one)
        assert "busy" in err and active(b), err
        ok("a desktop with a connected session is not evicted")
    cli(b, "handoff", "eviction test", **one)
    await asyncio.sleep(5)
    _, err = cli(c, "start", status=1, **one)
    assert "busy" in err and active(b), err
    ok("a desktop in a pending handoff is not evicted")
    cli(b, "release")
    cli(b, "stop")


async def login_checks(port):
    login = "owndesk-login"
    if (DATA / token(login)).exists():
        print("SKIP saved sign-ins: this host already has a login profile")
        return
    made.append(login)
    env = dict(os.environ)
    env.pop("T3CODE_THREAD_ID", None)
    env.pop("AGENT_DESKTOP_ID", None)
    waited = subprocess.run([CLI, "login", "--timeout", "1"], env=env, capture_output=True, text=True, timeout=120)
    assert waited.returncode == 124 and "agent-desktop release" in waited.stderr, (waited.returncode, waited.stderr)
    cli(login, "handoff-active")  # Still waiting for the human.
    cli(login, "release")
    cli(login, "stop")
    ok("login gives up at its timeout and leaves the handoff for the human to release")
    proc = subprocess.Popen([CLI, "login", "--timeout", "120", f"http://127.0.0.1:{port}/set"],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    url = proc.stdout.readline().strip()
    assert url.startswith("http://127.0.0.1:") and "vnc.html" in url, url
    cookies = DATA / token(login) / "chrome/Default/Cookies"
    for _ in range(90):  # Chrome's cold start is slow on this laptop.
        if cookies.exists() and getattr(Cookie, "was_set", False):
            break
        await asyncio.sleep(1)
    assert cookies.exists() and getattr(Cookie, "was_set", False), "Chrome never loaded the sign-in page"
    await asyncio.sleep(3)

    early = new_id("early")
    cli(early, "start")
    # journald can miss the unit of a short-lived logger, so search by token instead.
    wanted = f"Not copying sign-ins into {token(early)}"
    for _ in range(10):
        log = subprocess.check_output(["journalctl", "--user", "--since", "-2min", "--no-pager", "-o", "cat"], text=True)
        if wanted in log:
            break
        await asyncio.sleep(1)
    assert wanted in log, "The journal does not say why sign-ins were not copied."
    assert not (DATA / token(early) / "chrome/Default/Cookies").exists()
    cli(early, "stop")
    ok("a desktop started while login is open is not seeded, and says so in its journal")

    cli(login, "release")
    out, err = proc.communicate(timeout=60)
    assert proc.returncode == 0 and "Saved." in out and not active(login), (proc.returncode, out, err)
    ok("login: " + out.strip().splitlines()[-1])

    seeded = new_id("seeded")
    async with client(server, seeded) as s:
        out = text(await call(s, f"page = browser(); page.goto('http://127.0.0.1:{port}/show'); log(page.inner_text('body'))"))
        assert "owndesk_seed=yes" in out, out
    ok(f"a new desktop's Chrome sends the saved cookie ({out.strip()}); profile copied")
    cli(seeded, "stop")
    assert not [p for p in (DATA / token(login) / "chrome").iterdir() if p.name.startswith("Singleton")]
    pruned = subprocess.check_output([CLI, "prune", "--days", "0", "--dry-run"], env=env, text=True)
    assert token(login) not in pruned, pruned
    ok("prune --days 0 --dry-run does not list the login profile")


async def main():
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Cookie)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        parked = await worker_checks()
        await eviction_checks(parked)
        await login_checks(httpd.server_address[1])
    finally:
        for name in made:
            subprocess.run([CLI, "release"], env=dict(os.environ, AGENT_DESKTOP_ID=name), capture_output=True)
            subprocess.run([CLI, "stop"], env=dict(os.environ, AGENT_DESKTOP_ID=name), capture_output=True)
            for root in (DATA, STATE):
                shutil.rmtree(root / token(name), ignore_errors=True)


asyncio.run(main())

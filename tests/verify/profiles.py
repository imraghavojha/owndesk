"""Exercise real Chrome cookie persistence through login, divergent profiles, prune and a browser crash."""
import asyncio
from contextlib import contextmanager
from hashlib import sha256
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import secrets
import signal
import sys
from threading import Thread
import time

from report import HISTORICAL, ORIGINAL
from lab import HOME, is_active, require, run_lab, until
from runtime import DATA, token, verify_desktop

PRIOR = HOME / "previous-fixture"


@contextmanager
def local_site(original, *, labels=()):
    accounts = {name: secrets.token_hex(12) for name in ("shared", "changed", *labels)}
    # Recreate only the server's expectation after switching releases. Cookies
    # have to come from the old browser profile even when the local port changes.
    accounts["original"] = sha256(original.encode()).hexdigest()[:24]
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Cache-Control", "no-store")
            if self.path.removeprefix("/set/") in accounts and self.path.startswith("/set/"):
                value = accounts[self.path.split("/")[-1]]
                self.send_header("Set-Cookie", f"lab={value}; Max-Age=86400; HttpOnly; SameSite=Strict; Path=/")
                body = b'<script>location.replace("/account")</script>'
            else:
                cookies = SimpleCookie(self.headers.get("Cookie", ""))
                current = next((key for key, val in accounts.items()
                                if "lab" in cookies and cookies["lab"].value == val), "anonymous")
                if self.path == "/account":
                    seen.append(current)
                body = f'<h1>{current}</h1><a href="/set/changed">Switch account</a>'.encode()
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        runner = Thread(target=server.serve_forever, daemon=True)
        runner.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", seen
        finally:
            server.shutdown()
            runner.join(3)


def profile(thread):
    return DATA / token(thread) / "chrome"


async def read(lab, session, site, expected, route="/account"):
    url, seen = site
    prior = len(seen)
    actual = await lab.ask(session, f"""p = browser()
p.goto({url + route!r})
p.wait_for_url('**/account')
log(p.get_by_role('heading').inner_text())""")
    require(seen[prior:] == [expected] and actual == expected, "server and page must agree")
    lab.event("auth-read")


async def login(lab, site):
    owner = lab.new(login=True)
    early = lab.new("early")
    server, seen = site
    proc = await asyncio.create_subprocess_exec(lab.cli, "login", "--timeout", "100", server + "/set/shared",
                                               stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        async with asyncio.timeout(75):
            require(b"vnc.html" in await proc.stdout.readline(), "login viewer")
            await until(lambda: seen[-1:] == ["shared"], timeout=30)
            lab.observe(owner)
            verify_desktop(lab.release, owner, worker=False, chrome=True)
            async with lab.connect(early) as session:
                await read(lab, session, site, "anonymous")
            lab.stop(early)
            lab.command(owner, "release")
            out, _ = await proc.communicate()
            require(proc.returncode == 0 and b"Saved." in out, "login did not save")
            lab.stopped(owner)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    return owner, early


async def prepare(lab):
    original = lab.new("pre-existing")
    base = sys.argv[3]
    require(base in (HISTORICAL, ORIGINAL) and len(lab.release.name) >= 7 and
            base.startswith(lab.release.name) and not PRIOR.exists(), "wrong original")
    with local_site(original) as site:
        async with lab.connect(original) as session:
            await read(lab, session, site, "original", "/set/original")
            await lab.ask(session, """subprocess.run(
                ['xfconf-query', '-c', 'xfwm4', '-p', '/general/double_click_time', '-s', '420'], check=True)""")
            verify_desktop(lab.release, original, chrome=True)
        lab.stop(original)
    PRIOR.write_text(original)


async def test(lab):
    original = PRIOR.read_text()
    require(re.fullmatch("odv-pre-existing-[0-9a-f]{12}", original) and profile(original).is_dir(),
            "missing original")
    lab.made.append(original)
    with local_site(original) as site:
        started = time.monotonic()
        async with lab.connect(original) as session:
            await read(lab, session, site, "original")
            verify_desktop(lab.release, original, chrome=True)
            value = await lab.ask(session, """log(subprocess.check_output(
                ['xfconf-query', '-c', 'xfwm4', '-p', '/general/double_click_time'], text=True))""")
            require(value == "420", "changed window setting")
            lab.event("upgrade-ok", cold_ms=round((time.monotonic()-started) * 1000))
        lab.stop(original)
        owner, early = await login(lab, site)

        a, b = lab.new("first"), lab.new("second")
        async with lab.connect(a) as first, lab.connect(b) as second:
            await read(lab, first, site, "shared")
            await read(lab, second, site, "shared")
            for thread in (a, b):
                verify_desktop(lab.release, thread, chrome=True)
            await lab.ask(first, """p.get_by_role('link', name='Switch account').click()
p.get_by_role('heading', name='changed').wait_for()""")
            await read(lab, first, site, "changed")
            await read(lab, second, site, "shared")
        for thread in (a, b):
            lab.stop(thread)
        # Age only synthetic root timestamps to exercise the actual 30-minute cache sweep.
        markers = []
        for thread in (a, b, original):
            path = profile(thread)
            require(not (path / "SingletonLock").is_symlink(), "stale Chrome lock")
            mark = path / "Default/Cache/test-entry"
            mark.parent.mkdir(exist_ok=True)
            mark.touch()
            markers.append(mark)
            ago = time.time() - 3600
            os.utime(path.parent, (ago, ago))
        lab.command(a, "prune")
        require(all(not p.exists() for p in markers) and profile(owner).is_dir(), "prune scope")
        for thread, expected in ((original, "original"), (early, "anonymous")):
            async with lab.connect(thread) as session:
                await read(lab, session, site, expected)
            lab.stop(thread)
        async with lab.connect(b) as second, lab.connect(a) as first:
            await read(lab, second, site, "shared")
            await read(lab, first, site, "changed")
            primary = int((profile(a) / "SingletonLock").readlink().name.rsplit("-", 1)[1])
            with_pid = os.pidfd_open(primary)
            try:
                verify_desktop(lab.release, a, chrome=True)
                signal.pidfd_send_signal(with_pid, signal.SIGKILL)
            finally:
                os.close(with_pid)
            await until(lambda: not Path(f"/proc/{primary}").exists())
            require(is_active(a) and is_active(b), "browser crash took down a service")
            await read(lab, second, site, "shared")
            await read(lab, first, site, "changed")
            verify_desktop(lab.release, a, chrome=True)
        lab.stop(a)
        lab.stop(b)
        require(len(site[1]) == 14, "incorrect number of page reads")
        lab.event("profiles-ok", reads=len(site[1]), changed=1, crashed=1)


async def recheck(lab):
    # Do not seed, copy or set a cookie during this check. Both the server
    # and the browser must recognize the same original stopped profile.
    original = PRIOR.read_text()
    require(re.fullmatch("odv-pre-existing-[0-9a-f]{12}", original) and profile(original).is_dir(),
            "missing original")
    lab.made.append(original)
    with local_site(original) as site:
        async with lab.connect(original) as session:
            await read(lab, session, site, "original")
            verify_desktop(lab.release, original, chrome=True)
        lab.stop(original)
    lab.event("retained-login", reads=1)


if __name__ == "__main__":
    if sys.argv[2:3] == ["prepare"]:
        run_lab(prepare, "upgrade")
    elif sys.argv[2:] in (["rollback"], ["reinstall"]):
        run_lab(recheck, sys.argv[2])
    else:
        run_lab(test, "profiles")

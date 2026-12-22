"""Things agents do every day that once cost them time: downloads, tabs, dialogs, typing and stray kills."""
import asyncio
import http.server
import os
from pathlib import Path
import shutil
import sys
import threading
import time
from uuid import uuid4

from protocol import call, client
from verify.runtime import DATA, STATE, downloads, run_cli, token

release = Path(sys.argv[1])
names = [f"owndesk-everyday-{uuid4().hex[:8]}" for _ in range(2)]
editor = shutil.which("mousepad") or "gnome-text-editor"
PAGE = b"""<title>Everyday</title><a href=/report.csv download>Report</a> <a href=/slow.bin download>Slow</a><button
onclick="this.textContent='Clicked'">Press</button><p>"""


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        file = self.path in ("/report.csv", "/slow.bin")
        body = b"a,b\n1,2\n" if file else PAGE
        self.send_response(200)
        self.send_header("Content-Type", "text/csv" if file else "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.path == "/slow.bin":
            self.wfile.write(body[:4])
            self.wfile.flush()
            time.sleep(3)
            body = body[4:]
        self.wfile.write(body)

    def log_message(self, *args):
        pass


async def ask(session, code, **options):
    return "".join(block.text for block in await call(session, code, **options) if block.type == "text")


def ok(message):
    print("PASS", message, flush=True)


async def download_checks(session, name, url):
    folder = downloads(release, name)
    out = await ask(session, f"""page = browser(); page.goto({url!r})
with page.expect_download(timeout=5000) as event:
    page.get_by_role('link', name='Report').click()
log(event.value.suggested_filename, downloads)
assert event.value.path().read_text() == 'a,b\\n1,2\\n'""")
    assert out.split() == ["report.csv", str(folder)], out
    # A plain mouse click, with no Playwright call waiting for the file.
    await ask(session, """box = page.get_by_role('link', name='Report').bounding_box()
x, y = page.evaluate("[screenX + (outerWidth-innerWidth)/2, screenY + outerHeight-innerHeight]")
pyautogui.click(x + box['x'] + 8, y + box['y'] + 8); time.sleep(1)""")
    out = await ask(session, "import os; log(sorted(os.listdir(downloads)))")
    assert out.strip() == "['report (1).csv', 'report.csv']", out
    assert (folder / "report.csv").read_bytes() == b"a,b\n1,2\n"
    # A second client on the same desktop, and a file slower than the timeout.
    async with client(release / "mcp/server.py", name) as other:
        out = await ask(other, """page = browser()
with page.expect_download(timeout=1500) as event:
    page.get_by_role('link', name='Slow').click()
log(event.value.path().stat().st_size)""")
        assert out.strip() == "8", out
        # Chrome finishes this one after its client has gone.
        await ask(other, "page.get_by_role('link', name='Slow').click(); time.sleep(.5)")
    for _ in range(40):
        saved = sorted(path.name for path in folder.iterdir())
        if "slow (1).bin" in saved:
            break
        await asyncio.sleep(.25)
    assert saved == ["report (1).csv", "report.csv", "slow (1).bin", "slow.bin"], saved


async def desktop_checks(a, b, url):
    out = await ask(a, f"""launch('google-chrome', {url!r}, wait=0); time.sleep(3)
start = time.monotonic(); page.get_by_role('button').click()
log(page.get_by_role('button').inner_text(), time.monotonic() - start < 5)""")
    assert out.splitlines()[0] == "Clicked True", out
    ok("a page covered by a new tab still takes clicks")

    await ask(b, "log(launch('galculator'))")
    pid = (await ask(b, "log(subprocess.check_output(['pgrep','-n','galculator'], text=True))")).strip()
    # These run in desktop a and aim at desktop b, by number and by name.
    out = await ask(a, f"""for command in (['kill', '-9', {pid!r}], ['pkill', '-9', 'galculator']):
    log(subprocess.run(command, capture_output=True).returncode)
child = subprocess.Popen(['sleep', '60']); child.kill(); log(child.wait())""")
    assert out.split() == ["1", "1", "-9"] and Path(f"/proc/{pid}").exists(), out
    # A test account may lack sudo rights, but the signal limit must not be what stops it.
    out = await ask(a, """done = subprocess.run(['sudo', '-n', 'id', '-u'], capture_output=True, text=True)
log(done.returncode, done.stdout, done.stderr)""")
    assert out.split()[:2] == ["0", "0"] or "password" in out or "sudoers" in out, out
    ok("one desktop cannot kill another desktop's app, and can still stop its own processes")

    out = await ask(b, """pyautogui.write('1122'); pyautogui.press('*'); pyautogui.write('11')
pyautogui.press('enter'); time.sleep(.5); log(ui(max_lines=5000))""")
    assert "12342" in out, out
    ok("repeated digits arrive in an app that animates its keys")

    out = await ask(b, f"pyautogui.hotkey('ctrl', 'q'); time.sleep(1); log(launch({editor!r}))")
    assert "[focused]" in out, out
    out = await ask(b, """paste_text('Zürich'); pyautogui.hotkey('ctrl', 's')
deadline = time.monotonic() + 10
while 'Save As' not in windows() and time.monotonic() < deadline: time.sleep(.05)""")
    assert "New or newly focused window:" in out and "Save As" in out, out
    out = await ask(b, "log(ui())")
    assert "Name:" in out, out
    ok("a dialog that takes the focus is reported and can be read at once")


async def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    try:
        async with client(release / "mcp/server.py", names[0]) as a, client(release / "mcp/server.py", names[1]) as b:
            await download_checks(a, names[0], url)
            await download_checks(b, names[1], url)
            ok("each desktop keeps its own downloads under their real names")
            await desktop_checks(a, b, url)
            scratch = [Path((await ask(s, "import tempfile; log(tempfile.gettempdir())")).strip()) for s in (a, b)]
            assert scratch == [Path(f"/tmp/owndesk-{token(name)}") for name in names]
            assert all(any(path.iterdir()) for path in scratch)
        for name in names:
            assert run_cli(release / "bin/agent-desktop", name, "stop", timeout=60).returncode == 0
        assert not any(path.exists() for path in scratch)
        assert all((downloads(release, name) / "report.csv").is_file() for name in names)
        ok("stopping a desktop clears its temporary files and keeps its downloads")
    finally:
        server.shutdown()
        for name in names:
            run_cli(release / "bin/agent-desktop", name, "stop", timeout=60)
            for path in (DATA / token(name), STATE / token(name), downloads(release, name)):
                shutil.rmtree(path, ignore_errors=True)


asyncio.run(main())

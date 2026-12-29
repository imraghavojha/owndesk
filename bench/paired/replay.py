"""Run inside a fresh test VM with both desktop stacks installed. No model required."""
import argparse
import base64
import json
import os
from pathlib import Path
import selectors
import subprocess
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import unquote

HOME = Path.home()
OWN = HOME / ".local/lib/owndesk/current"
T3 = "/usr/local/lib/t3os/desktop_mcp.py"
CLOCK = time.monotonic


def ms(start):
    return round(1000 * (CLOCK() - start), 2)


def wait(cond, message, seconds=15):
    until = CLOCK() + seconds
    while not cond():
        if CLOCK() > until:
            raise TimeoutError(message)
        time.sleep(.01)


class Site(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        if self.server.clicks:
            self.wfile.write(b"""<!doctype html><title>Click probe</title>
              <button style="position:fixed;inset:0">0</button><script>
              const button = document.querySelector('button');
              let n = 0;
              button.onclick = e => {
                  button.textContent = String(++n);
                  const value = e.isTrusted && e.button === 0 ? n : 'unexpected';
                  fetch('/value/'+value,{method:'POST'});
              };
              requestAnimationFrame(()=>requestAnimationFrame(()=>fetch('/ready',{method:'POST'})));
              </script>""")
            return
        self.wfile.write(b"""<!doctype html><title>Paired web</title>
          <form><input autofocus autocomplete="off"></form><output></output><script>
          const e = document.querySelector('input');
          e.onfocus=()=>fetch('/ready',{method:'POST'});
          document.forms[0].onsubmit = ev => {
              ev.preventDefault();
              document.querySelector('output').textContent=e.value;
              fetch('/value/'+encodeURIComponent(e.value),{method:'POST'});
              e.value='';
          }
          </script>""")

    def do_POST(self):
        if self.path == '/ready':
            self.server.ready = True
        elif self.path.startswith('/value/'):
            self.server.acks.append(CLOCK())
            self.server.answers.append(unquote(self.path[7:]))
        self.send_response(204)
        self.end_headers()


class Driver:
    def __init__(self, own, key):
        self.own = own
        self.env = dict(os.environ, T3CODE_THREAD_ID=key)
        self.seq = 0
        launch = [OWN/"bin/agent-desktop", "mcp"] if own else ["python3", "-u", T3]
        self.proc = subprocess.Popen(launch, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.proc.stdout, selectors.EVENT_READ)

    def rpc(self, method, params, notify=False):
        self.seq += 1
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            msg["id"] = self.seq
        self.proc.stdin.write((json.dumps(msg) + "\n").encode())
        self.proc.stdin.flush()
        if notify:
            return
        while self.selector.select(65):
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("MCP process exited")
            reply = json.loads(line)
            if reply.get('id') == self.seq:
                if 'error' in reply:
                    raise RuntimeError(str(reply['error'])[:260])
                return reply['result']
        raise TimeoutError(method)

    def call(self, name, **args):
        # T3 OS 0.0.8 retains keyed desktops for 30 minutes after disconnect.
        # These trials expect a fresh screen and wait for it to be reclaimed.
        out = self.rpc("tools/call", dict(name=name, arguments=args))
        if out.get("isError"):
            raise RuntimeError(str(out['content'][0].get('text', 'error'))[:320])
        return out['content']

    def py(self, code):
        return self.call("python", code=code)

    def init(self):
        self.rpc("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                  clientInfo=dict(name="paired", version="1")))
        self.rpc("notifications/initialized", {}, True)
        if self.own:
            self.py("log(windows())")
        else:
            self.call("screen_info")

    def submit(self, value):
        if self.own:
            self.py(f"type_text({value!r}); key('enter')")
        else:
            self.call("type_text", text=value)
            self.call("key", keys="Return")

    def click(self):
        if self.own:
            self.py("pyautogui.click(640, 400)")
        else:
            self.call("click", x=640, y=400)

    def close(self):
        self.selector.close()
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        if self.own:
            subprocess.run([OWN/'bin/agent-desktop','stop'], env=self.env, check=True,
                           stdout=subprocess.DEVNULL, timeout=40)
        else:
            wait(lambda: not subprocess.check_output(['t3os-space','list']).strip(), 'space teardown', 30)


def trial(own, app, batch, label=None, settle_ms=0):
    key = "bench-" + uuid.uuid4().hex
    out = dict(batch=batch, stack=label or ("owndesk" if own else "t3os"), app=app, correct=False, inputs=[])
    target = HOME / key
    site = None
    if app in ('web', 'click'):
        site = ThreadingHTTPServer(('127.0.0.1', 0), Site)
        site.acks, site.clicks = [], app == 'click'
        site.answers, site.ready = [], False
        Thread(target=site.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{site.server_port}/"
    start = CLOCK()
    driver = Driver(own, key)
    try:
        driver.init()
        out['init_ms'] = ms(start)
        if site:
            if own:
                driver.py(f"launch('chrome',{url!r},wait=0)")
            else:
                driver.call("open_url", url=url)
            wait(lambda: site.ready, 'page ready' if site.clicks else 'web focus', 35)
        else:
            if own:
                driver.py(f"launch('python3','{HOME}/fixture.py','{target}',wait=0)")
            else:
                driver.call("launch", command=f"python3 {HOME}/fixture.py {target}")
            wait(lambda: target.with_suffix(".ready").exists(), 'native focus')
        out['focus_ms'] = ms(start)
        if settle_ms:
            out['settle_ms'] = settle_ms
            time.sleep(settle_ms / 1000)
        expected = []
        clicks = app == 'click'
        for value in map(str, range(1, 13)) if clicks else ["hello42", "café", "open report 12345"]:
            expected.append(value)
            tick = CLOCK()
            if clicks:
                driver.click()
            else:
                driver.submit(value)
            def values():
                if site:
                    return site.answers
                return target.read_text().splitlines() if target.exists() else []
            wait(lambda: len(values()) >= len(expected), 'input acknowledgment', 5)
            out['inputs'].append(dict(ms=ms(tick), value=values()[-1]))
            if clicks:
                out['inputs'][-1]['ack_ms'] = round(1000 * (site.acks[-1] - tick), 2)
            if values() != expected:
                raise ValueError('incorrect field content')
            if len(expected) == 1:
                out['first_ms'] = ms(start)
        out['completed_ms'] = ms(start)
        tick = CLOCK()
        data = driver.py("display(screenshot())") if own else driver.call("screenshot")
        out['shot_ms'] = ms(tick)
        png = base64.b64decode(next(x['data'] for x in data if x['type']=='image'), validate=True)
        if not png.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError("invalid screenshot")
        out['png_bytes'] = len(png)
        out['size'] = [int.from_bytes(png[i:i+4],'big') for i in (16,20)]
        out['correct'] = True
    except Exception as err:
        out['error'] = repr(err)
    finally:
        out['elapsed_ms'] = ms(start)
        try:
            driver.close()
        finally:
            if site:
                site.shutdown()
                site.server_close()
            target.unlink(missing_ok=True)
            target.with_suffix(".ready").unlink(missing_ok=True)
            print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batches', type=int, default=1)
    parser.add_argument('--app', choices=['native','web','both','click'], default='both')
    parser.add_argument('--settle-ms', type=int, default=0,
                        help='Controlled delay between fixture readiness and the first input')
    parser.add_argument('--compare-sessions', action='store_true',
                        help='Compare XFCE and Openbox via a temporary user service override in this VM')
    args = parser.parse_args()
    if os.getuid() == 0 or not (HOME/'.paired-disposable').is_file():
        raise SystemExit("disposable VM account required")
    if args.batches < 1:
        parser.error("positive batch count required")
    if not 0 <= args.settle_ms <= 10000:
        parser.error("settle delay must be between 0 and 10000 ms")
    ctl = ["systemctl", "--user"]
    override = Path(os.environ["XDG_RUNTIME_DIR"]) / "systemd/user/agent-desktop@.service.d/90-paired.conf"
    if args.compare_sessions:
        override.parent.mkdir(parents=True, exist_ok=True)
        override.touch(exist_ok=False)
    try:
        for batch in range(args.batches):
            for app in ['native', 'web'] if args.app == 'both' else [args.app]:
                for first in [True, False] if batch % 2 == 0 else [False, True]:
                    if args.compare_sessions:
                        session = "xfce" if first else "openbox"
                        override.write_text("[Service]\nEnvironment=OWNDESK_SESSION=" + session + "\n")
                        subprocess.run([*ctl, "daemon-reload"], check=True)
                        trial(True, app, batch, session, args.settle_ms)
                    else:
                        trial(first, app, batch, settle_ms=args.settle_ms)
    finally:
        if args.compare_sessions:
            override.unlink()
            subprocess.run([*ctl, "daemon-reload"], check=True)

"""Small synchronous stdio MCP client. One per concurrent private desktop."""
import base64
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import select
import shlex
import socket
import subprocess
import time

from schedule import PLAN
from metrics import Failure, HOME, UID, milliseconds, now, require

ROOT = HOME / ".local/lib/owndesk/current"
CLI = ROOT / "bin/agent-desktop"
VERSION = "2025-06-18"


def until(probe, reason, seconds=6):
    end = now() + seconds
    while True:
        value = probe()
        if value:
            return value
        if now() >= end:
            raise Failure(reason)
        time.sleep(.025)


def label_error(text):
    # Do not export tool results, paths, screen contents or debug endpoints.
    low = text.lower()
    labels = ("acknowledged input", "timeout", "timed out", "badwindow", "no such key",
              "cgroup", "closed", "busy", "launch", "desktop slots", "worker exited",
              "assertionerror", "chrome", "clipboard", "paste", "policy", "focus",
              "connection", "display", "failed", "traceback")
    return "mcp:" + (",".join(s for s in labels if s in low) or "other")


def env(thread, cap):
    return dict(os.environ, T3CODE_THREAD_ID=thread, AGENT_DESKTOP_MAX=str(cap))


def token(thread):
    return hashlib.sha256(thread.encode()).hexdigest()[:12]


def spaces():
    # The same read-only query as t3os-space list. Don't charge a Python
    # interpreter startup to T3OS on every grader poll during teardown.
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(5)
        client.connect("/tmp/t3os-spaces/ctl.sock")
        client.sendall(b'{"op":"list"}\n')
        with client.makefile("rb") as stream:
            return json.loads(stream.readline())["spaces"]


def locate(desk, color):
    # Derive coordinates solely from the public screenshot, including decorations.
    from PIL import Image
    parts = (desk.tool("screenshot", "frame") if desk.t3 else
             desk.tool("python", "frame", code="view(0)"))
    part, = [p for p in parts if p["type"] == "image"]
    with Image.open(BytesIO(base64.b64decode(part["data"], validate=True))) as frame:
        require(frame.format == "PNG", "frame-format")
        small = frame.convert("RGB").resize((frame.width // 8, frame.height // 8), Image.Resampling.NEAREST)
        points = [(x, y) for y in range(small.height) for x in range(small.width)
                  if small.getpixel((x, y)) == color]
        if len(points) > 50:
            return tuple(round(8 * sum(axis) / len(axis) + 4) for axis in zip(*points))


class Desktop:
    def __init__(self, arm, thread, cap, calls, *, keyed=False):
        self.t3 = arm == "t3"
        self.keyed = keyed
        self.thread = thread
        self.env = env(thread, cap)
        self.calls = calls
        self.proc = None
        self.display = None
        self.deadline = now() + 90
        self.ident = 0

    def start(self):
        cmd = ["/usr/bin/python3", "/usr/local/lib/t3os/desktop_mcp.py"] if self.t3 else [CLI, "mcp"]
        self.proc = subprocess.Popen(cmd, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
        meta = dict(protocolVersion=VERSION, capabilities={}, clientInfo=dict(name="paired", version="1"))
        hello = self.rpc("initialize", meta)
        require(hello["protocolVersion"] == VERSION, "protocol")
        require(hello["serverInfo"]["name"] == ("desktop" if self.t3 else "pyautogui"), "server")
        self.rpc("notifications/initialized", {}, notify=True)
        names = {v["name"] for v in self.rpc("tools/list", {})["tools"]}
        require({"launch", "screen_info", "key", "open_url", "type_text", "windows",
                 "screenshot"} <= names if self.t3 else names == {"python"}, "schema")

    def rpc(self, method, params, *, notify=False, stage=None):
        frame = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            self.ident += 1
            frame["id"] = self.ident
        payload = json.dumps(frame, ensure_ascii=False).encode() + b"\n"
        t = now()
        trace = {"op": stage or method, "in_bytes": len(payload)}
        self.calls.append(trace)
        try:
            require(t < self.deadline, "budget")
            self.proc.stdin.write(payload)
            self.proc.stdin.flush()
            if notify:
                return
            data = bytearray()
            while not data.endswith(b"\n"):
                timeout = self.deadline - now()
                if timeout <= 0 or not select.select([self.proc.stdout], [], [], timeout)[0]:
                    raise Failure("rpc-deadline")
                part = os.read(self.proc.stdout.fileno(), 65536)
                require(part, "rpc-eof")
                data.extend(part)
                require(len(data) < 16 << 20, "reply-size")
            trace["out_bytes"] = len(data)
            reply = json.loads(data)
            require(reply["id"] == self.ident and reply["jsonrpc"] == "2.0", "reply-id")
            require("result" in reply, "rpc-error")
            result = reply["result"]
            if result.get("isError"):
                raise Failure(label_error(" ".join(x.get("text", "") for x in result["content"])))
            return result
        except Exception as exc:
            trace["error"] = str(exc) if isinstance(exc, Failure) else type(exc).__name__
            raise
        finally:
            trace["ms"] = milliseconds(t)

    def tool(self, name, stage, **arguments):
        params = dict(name=name, arguments=arguments)
        # 0.0.8 retains keyed sessions for 30 minutes. Fresh jobs use
        # anonymous MCP sessions, which are reclaimed on disconnect.
        if self.t3 and self.keyed:
            params["_meta"] = {"threadId": self.thread}
        return self.rpc("tools/call", params, stage=name + "." + stage)["content"]

    def text(self, name, stage, **arguments):
        parts = self.tool(name, stage, **arguments)
        require(all(p["type"] == "text" for p in parts), "text-result")
        return "".join(p["text"] for p in parts).strip()

    def python(self, code, stage):
        require(not self.t3, "unexpected-python")
        return self.text("python", stage, code=code)

    def screen(self):
        if self.t3:
            info = self.text("screen_info", "private")
            match = re.search(r"Private screen: space (\d+), DISPLAY=(:\d+)\.", info)
            require(match and int(match[1]) + 100 == int(match[2][1:]), "private-display")
            self.display = match[2]
            self.desk = match[1]
            if self.keyed:
                require(Path("/tmp/t3os-spaces/by-key", self.thread).read_text().strip() == self.display,
                        "thread-map")
            else:
                require(self.desk in spaces(), "missing-space")
        else:
            self.python("log(windows())", "private")
            self.bind_own_display()

    def bind_own_display(self):
        """Resolve the running desktop without issuing another MCP command."""
        require(not self.t3, "wrong-adapter")
        self.desk = token(self.thread)
        runtime = Path(f"/run/user/{UID}/agent-desktop-{self.desk}")
        self.display = (runtime / "display").read_text().splitlines()[0]
        require(re.fullmatch(":[2-9][0-9]", self.display), "private-display")
        self.xauth = str(runtime / "Xauthority")

    def read(self, *args):
        # External grader only. No focus, clipboard or X input writes here.
        env_x = dict(os.environ, DISPLAY=self.display)
        if not self.t3:
            env_x["XAUTHORITY"] = self.xauth
        proc = subprocess.run(args, env=env_x, capture_output=True, timeout=2)
        return proc.stdout.decode(errors="replace") if not proc.returncode else ""

    def focus(self, title, seconds=12):
        return until(lambda: title in self.read("xdotool", "getactivewindow", "getwindowname"),
                     "focus:" + ("editor" if title.endswith(".txt") else "browser"), seconds)

    def launch(self, path):
        args = ["mousepad", "--disable-server", str(path)]
        if self.t3:
            self.text("launch", "editor", command=shlex.join(args))
        else:
            self.python(f"launch(*{args!r}, wait=0)", "editor")
        self.focus(path.name)

    def open_url(self, url):
        if self.t3:
            self.text("open_url", "web", url=url)
        else:
            self.python(f"launch('chrome', {url!r}, wait=0)", "web")

    def keys(self, *actions, stage):
        """Batch until a focus change. A tuple is a single text insertion."""
        code, keys = [], []

        def flush():
            if keys:
                self.text("key", stage, keys=" ".join(keys))
                keys.clear()

        for action in actions:
            if isinstance(action, tuple):
                if self.t3:
                    flush()
                    self.text("type_text", stage, text=action[0])
                else:
                    fn = "pyautogui.write" if action[0].isascii() else "paste_text"
                    if PLAN.get("native_keys"):
                        fn = "type_text"
                    code.append(f"{fn}({action[0]!r})")
            elif self.t3:
                keys.append(action)
            else:
                chord = action.lower().replace("return", "enter").split("+")
                fn = "key" if PLAN.get("native_keys") else "pyautogui.hotkey"
                code.append(f"{fn}(*{chord!r})")
        if self.t3:
            flush()
        else:
            self.python("\n".join(code), stage)

    def disconnect(self):
        try:
            self.proc.stdin.close()
            require(self.proc.wait(timeout=8) == 0, "client-exit")
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            self.proc.wait(timeout=4)
            raise Failure("client-hang")
        finally:
            self.proc.stdout.close()
            self.proc = None

    def stop(self):
        if not self.proc:
            return
        start = now()
        try:
            self.disconnect()
            disconnected = milliseconds(start)
        finally:
            if not self.t3:
                status = subprocess.run([CLI, "stop"], env=self.env, capture_output=True, timeout=35)
                require(status.returncode == 0, "stop")
            elif self.display and not self.keyed:
                until(lambda: self.desk not in spaces(), "space-cleanup", 35)
        return disconnected

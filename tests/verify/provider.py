"""Opt-in, administrator-side Responses API client for one disposable evaluation.

Never run in CI. No API key is installed, put on a command line or passed to the
evaluation user. This process exits with verify.service. Use only synthetic data.
"""
from decimal import Decimal
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory

MAX_OUTPUT = 2048
MAX_BYTES = 6 << 20


def post(key, request):
    client = HTTPSConnection("api.openai.com", timeout=90)
    try:
        client.request("POST", "/v1/responses", body=json.dumps(request),
                       headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError("provider declined")
        return json.loads(response.read(MAX_BYTES))
    finally:
        client.close()


class Budget:
    def __init__(self, env):
        if env.get("CI") or env.get("OWNDESK_EVAL_APPROVAL") != "approved":
            raise ValueError("Explicit approval on a disposable VM required")
        self.model = env["OWNDESK_EVAL_MODEL"]
        self.key = env["OPENAI_API_KEY"]
        self.cap = Decimal(env["OWNDESK_EVAL_USD"])
        self.context = int(env["OWNDESK_EVAL_MAX_CONTEXT"])
        self.input = Decimal(env["OWNDESK_EVAL_INPUT_PER_MILLION"])
        self.output = Decimal(env["OWNDESK_EVAL_OUTPUT_PER_MILLION"])
        if (not re.fullmatch(r"[A-Za-z0-9._-]{1,90}", self.model) or not self.key
                or not MAX_OUTPUT <= self.context <= 100_000_000
                or not all(x.is_finite() and x > 0 for x in (self.cap, self.input, self.output))):
            raise ValueError("Invalid evaluation settings")
        self.left = self.cap
        self.reserve = self.charge(self.context, MAX_OUTPUT)

    def charge(self, incoming, outgoing):
        return (incoming*self.input + outgoing*self.output)/1_000_000

    def once(self, payload, send=post):
        # Reserve the named model's entire context at uncached prices, before any request.
        # An ambiguous or timed-out request consumes the reservation and ends the run.
        tool = payload["tool"]
        if tool["type"] != "function" or tool["name"] != "python":
            raise ValueError("unsupported tool")
        if self.left < self.reserve:
            return {"stop": "budget"}
        self.left -= self.reserve
        reply = send(self.key, dict(model=self.model, reasoning={"effort": "medium"},
                                    input=payload["input"], tools=[tool], store=False,
                                    parallel_tool_calls=False, max_output_tokens=MAX_OUTPUT))
        usage = reply["usage"]
        incoming, outgoing = usage["input_tokens"], usage["output_tokens"]
        if (not 0 <= incoming <= self.context or not 0 <= outgoing <= MAX_OUTPUT
                or reply.get("status") != "completed"):
            raise RuntimeError("unverified charge")
        cost = self.charge(incoming, outgoing)
        self.left += self.reserve - cost
        calls = [obj for obj in reply["output"] if obj["type"] == "function_call"]
        if len(calls) > 1 or any(obj["name"] != "python" for obj in calls):
            raise RuntimeError("unassigned tool")
        return dict(call=calls[0] if calls else None, input_tokens=incoming, output_tokens=outgoing,
                    cost_upper_usd=str(cost))


def main():
    budget = Budget(os.environ)
    if budget.reserve > budget.left:
        raise ValueError("cap cannot cover one call")
    if sys.argv[1:] == ["check"]:
        return 0
    user = pwd.getpwnam("odverify")
    if os.getuid() in (0, user.pw_uid) or user.pw_dir != "/home/odverify":
        raise ValueError("separate administrator required")
    runtime = f"/run/user/{user.pw_uid}"
    clean = dict(PATH="/usr/bin:/bin", HOME=os.environ["HOME"])
    guest = ["sudo", "-u", user.pw_name, "env", "-i", "HOME="+user.pw_dir,
             "PATH=/usr/bin:/bin", "XDG_RUNTIME_DIR="+runtime, "DBUS_SESSION_BUS_ADDRESS=unix:path="+runtime+"/bus"]
    with TemporaryDirectory() as folder, socket.socket(socket.AF_UNIX) as listener:
        path = str(Path(folder) / "evaluation.sock")
        listener.bind(path)
        os.chmod(path, 0o600)
        subprocess.run(["sudo", "chown", user.pw_name, path], env=clean, check=True)
        os.chmod(folder, 0o711)
        listener.listen(1)
        listener.settimeout(.5)
        metadata = dict(socket=path, seed=secrets.randbits(48), model=budget.model, cap=str(budget.cap),
                        input_rate=str(budget.input), output_rate=str(budget.output), context=budget.context)
        subprocess.run([*guest, "tee", user.pw_dir+"/evaluation.json"], input=json.dumps(metadata).encode(),
                       stdout=subprocess.DEVNULL, env=clean, check=True)
        with subprocess.Popen([*guest, "systemctl", "--user", "start", "verify.service"], env=clean) as ctl:
            while ctl.poll() is None:
                try:
                    peer, _ = listener.accept()
                except TimeoutError:
                    continue
                with peer:
                    peer.settimeout(120)
                    try:
                        with peer.makefile("rb") as stream:
                            data = stream.readline(MAX_BYTES + 1)
                        if len(data) > MAX_BYTES:
                            raise ValueError("conversation limit")
                        result = budget.once(json.loads(data))
                    except Exception:
                        result = {"stop": "provider"}
                        budget.left = Decimal(0)
                    try:
                        peer.sendall(json.dumps(result).encode())
                    except OSError:
                        budget.left = Decimal(0)
            return ctl.returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit("Evaluation unavailable. Check explicit approval, upper price bounds, budget and disposable VM.")

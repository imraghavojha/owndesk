"""Verify a real Tailscale client against a local stub with no tailnet or credentials."""
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
from socketserver import UnixStreamServer
import subprocess
import shutil
import sys
from tempfile import TemporaryDirectory
from threading import Thread

if not __debug__ or not sys.platform.startswith("linux"):
    sys.exit("Run this check on Linux with Python assertions enabled.")
cli = Path(__file__).resolve().parents[2] / "bin/agent-desktop"
binary = shutil.which("tailscale")
if not binary:
    sys.exit("Add the Tailscale CLI to PATH. No daemon or account is needed.")
ts = Path(binary).resolve()
seen = []
secret = 'synthetic-private-node'


class Status(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        seen.append((self.command, self.path))
        if self.path != '/localapi/v0/status?peers=false':
            self.send_error(404)
            return
        body = json.dumps(self.server.response).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


with TemporaryDirectory() as tmp:
    root = Path(tmp)
    wrapper = root / 'tailscale'
    wrapper.write_text('#!/bin/sh\nexec "$TEST_CLIENT" --socket="$TEST_LOCAL_API" "$@"\n')
    wrapper.chmod(0o700)
    address = str(root / 'local.sock')
    env = dict(HOME=tmp, PATH=tmp + ':' + os.environ['PATH'], TEST_LOCAL_API=address, TEST_CLIENT=str(ts))
    with UnixStreamServer(address, Status) as server:
        serve = Thread(target=server.serve_forever, daemon=True)
        serve.start()
        try:
            for state, online, result in [('Running', True, 'running'), ('Running', False, 'offline'),
                                         ('NeedsMachineAuth', False, 'NeedsMachineAuth'), ('NeedsLogin', False, 'NeedsLogin'),
                                         ('Starting', False, 'Starting'), ('Stopped', False, 'Stopped'),
                                         ('NoState', False, 'NoState'), ('InUseOtherUser', False, 'InUseOtherUser')]:
                server.response = dict(BackendState=state, AuthURL=secret, Self=dict(Online=online, HostName=secret))
                output = subprocess.run([cli, 'network', '--tailscale', '--attempts', '1', '--timeout', '3', '--json'],
                                        capture_output=True, env=env, timeout=10, text=True)
                assert secret not in output.stdout + output.stderr
                report = json.loads(output.stdout)
                outcome = report['checks'][-1]
                assert outcome['id'] == 'network.tailscale' and outcome['detail'] == result, (state, outcome.get('detail'))
                assert output.returncode == int(result != 'running')
                print('PASS', result)
        finally:
            server.shutdown()
            serve.join(timeout=3)
    assert seen == [('GET', '/localapi/v0/status?peers=false')] * 8
    print('PASS eight status GETs, no peers, no private node or login URL in output')

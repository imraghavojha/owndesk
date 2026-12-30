"""Run a real, sandboxed Codex client on a prepared C project, without inference."""
from http.server import HTTPServer
from pathlib import Path
import os
import subprocess
import sys
import threading

import replay

name = sys.argv[1]
assert name.isalnum()
assert not (Path.home()/".codex").exists()
steps = [
    ("find", "git grep -l 'insufficient memory' -- zutil.c", "zutil.c"),
    ("policy", "test ! -w .git && test ! -w .. && test -w zutil.c && echo protected", "protected"),
    ("before", "grep -aFq 'insufficient memory' libz.a && echo built", "built"),
    ("edit", f'sed -i "s/insufficient memory/diagnostic {name}/" zutil.c', ""),
    ("diff", "git diff --check && git diff --name-only -- zutil.c", "zutil.c"),
    ("check", 'agent-check -j 1 "git fsck --no-progress" "make -sj2 test test64 > test.log"', "PASS 1\nPASS 2"),
    ("result", "grep -c 'test OK' test.log", "3"),
    ("compiled", f'grep -aFq "diagnostic {name}" libz.a && echo updated', "updated"),
]
with HTTPServer(("127.0.0.1", 0), replay.Replay) as server:
    server.task, server.profile, server.sandbox = "coding", "shell", "workspace-write"
    server.index, server.steps, server.calls = 0, steps, []
    thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
    thread.start()
    try:
        env = dict(HOME=os.environ["HOME"], USER=os.environ["USER"], LANG="C.UTF-8",
                   PATH=os.environ["PATH"], SHELL="/bin/bash")
        p = subprocess.run(replay.client(server, None), env=env,
                           capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    finally:
        server.shutdown()
        thread.join()
    if p.returncode or len(server.calls) != len(steps) or not all(c['ok'] for c in server.calls):
        raise RuntimeError((p.returncode, p.stderr[-240:], p.stdout[-300:], server.calls))
    print("Verified", len(server.calls), "sandboxed client calls")

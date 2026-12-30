"""Time complete patch checks on an offline host with a nonresponsive resolver."""
from pathlib import Path
from time import perf_counter
import hashlib
import json
import os
import shutil
import socket
import subprocess as sp
import sys
import tempfile


def git(*args):
    return sp.check_output(["git", *args], timeout=15)


def drain():
    n = 0
    while True:
        try:
            dns.recv(4096)
            n += 1
        except BlockingIOError:
            return n


os.environ["HOME"] = tempfile.mkdtemp()
shutil.copytree("/trial/source", "source")
os.chdir("source")
git("init", "-q")
git("add", "-f", ".")
git("-c", "user.name=Tester", "-c", "user.email=tester", "commit", "-qm", "base")
patch = Path("/trial/fix.diff").read_bytes()
git("apply", "--index", "/trial/fix.diff")
expected = git("diff", "--cached", "--binary", "HEAD")
assert expected == patch
print(git("--version").decode().strip(), file=sys.stderr)
dns = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
dns.bind(("127.0.0.1", 53))
dns.setblocking(False)
check = ("cd tests && python3 -B -m unittest test_doctor.OrphanTests."
         "test_the_folder_of_vite_plus_does_not_make_a_program_a_dev_server")
tools = {"before": "/usr/local/bin/agent-check", "after": "/trial/agent-check"}
modes = [["--files", "bin/t3os-doctor", "tests/test_doctor.py", "--"],
         ["--patch", "HEAD"], ["--combine", "-", "--"]]
for configured in (False, True):
    if configured:
        git("config", "--global", "user.email", "tester")
    for trial in range(3):
        for index, mode in enumerate(modes):
            for name in (list(reversed(tools)) if (index + trial) % 2 else tools):
                assert drain() == 0
                start = perf_counter()
                output = sp.check_output([tools[name], *mode, "-j1", check], timeout=30,
                                         input=patch if mode[0] == "--combine" else b"")
                elapsed = perf_counter() - start
                assert output == expected
                print(json.dumps(dict(configured=configured, trial=trial, mode=mode[0],
                                      tool=name, seconds=elapsed, queries=drain(),
                                      sha256=hashlib.sha256(output).hexdigest())), flush=True)

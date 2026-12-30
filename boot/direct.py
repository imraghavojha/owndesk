"""Send the same requests to disposable containers and KVM guests."""
import concurrent.futures as cf
import hashlib
import json
from pathlib import Path
import subprocess as sp
import time

runner = Path(__file__).resolve().parent/"runvm.sh"
modes = {
    "guest": ["bash", str(runner), "root.raw", "linux"],
    "container": ["docker", "run", "--rm", "-i", "--network=none", "--cap-drop=ALL",
                  "--security-opt=no-new-privileges", "--memory=256m", "--cpus=2",
                  "prepared", "bash", "-eo", "pipefail", "-c"],
}
suite = 'cd reference; git apply; python -B tests/test_doctor.py'
code = """
cd zlib
grep -aFq 'insufficient memory' build/libz.a
sed -i 's/insufficient memory/agent LABEL/' zutil.c
cd build
make -sj2 test test64 > log
test "$(grep -c 'test OK' log)" = 3
grep -aFq 'agent LABEL' libz.a
grep -c 'test OK' log
"""
inspect = """
test "$(id -u)" = 1000
test ! -e env
rg -l 'insufficient memory' zlib/zutil.c
python -B -c 'import ast; print(len(ast.parse(open("reference/bin/t3os-doctor").read()).body))'
sqlite3 :memory: "select json_array('ready', 2*3)"
"""
def invoke(mode, kind, name):
    cmd, stdin = inspect, b""
    if kind == "build":
        cmd = code.replace("LABEL", name)
    elif kind in ("fix", "regression"):
        cmd = suite
        stdin = Path("onlytest.patch" if kind == "regression" else "fix.patch").read_bytes()
    start = time.monotonic()
    result = sp.run([*modes[mode], cmd], input=stdin, capture_output=True, timeout=100)
    elapsed = round(time.monotonic()-start, 4)
    expected = int(kind == "regression")
    if result.returncode != expected:
        raise RuntimeError((mode,kind,result.returncode,result.stdout[-240:],result.stderr[-800:]))
    if kind == "regression":
        assert b"FAIL: test_the_folder_of_vite_plus" in result.stderr
    if kind == "fix":
        assert b"Ran 50 tests" in result.stderr and result.stderr.endswith(b"OK\n")
    if kind == "inspect":
        assert b'["ready",6]' in result.stdout and b"zlib/zutil.c" in result.stdout
    if kind == "build":
        assert result.stdout == b"3\n"
    return elapsed, hashlib.sha256(result.stdout).hexdigest()

for mode in modes:
    invoke(mode, "regression", "red")
    print(json.dumps(dict(mode=mode, regression="caught")))
for trial in range(4):
    for n, kind in [(1,"inspect"), (1,"build"), (4,"build"), (1,"fix")]:
        responses = set()
        for mode in (list(modes) if trial in (0,3) else list(reversed(modes))):
            start=time.monotonic()
            with cf.ThreadPoolExecutor(n) as pool:
                results = list(pool.map(lambda i: invoke(mode, kind, f"round{trial}job{i}"), range(n)))
            total = round(time.monotonic()-start,4)
            responses.update(h for _,h in results)
            print(json.dumps(dict(trial=trial, mode=mode, n=n, task=kind, total_s=total,
                                  times_s=[s for s,_ in results], sha256=results[0][1])))
        assert len(responses)==1

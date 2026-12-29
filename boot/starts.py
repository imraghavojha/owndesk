"""Installed tools on the upstream, disposable QEMU guest only."""
import hashlib, json, os, resource, shutil, socket, subprocess, time
from pathlib import Path


def emit(**row):
    print(json.dumps(row), flush=True)


def cache_clear():
    os.sync()
    subprocess.run(["sudo", "-n", "tee", "/proc/sys/vm/drop_caches"],
                   input=b"3\n", stdout=subprocess.DEVNULL, check=True)


assert os.environ["USER"] == "tester" and socket.gethostname() == "t3os-vm"
assert subprocess.check_output(["systemd-detect-virt", "--vm"], text=True).strip() in {"kvm","qemu"}
fs = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE,OPTIONS", "-T", str(Path.home())], text=True).strip()
assert fs.startswith(("xfs ", "btrfs "))
files = ["codex", "claude", "node", "bun"]
emit(mount=fs, progs=subprocess.check_output(["btrfs","--version"], text=True).strip() if shutil.which("btrfs") else None)
commands = {tool:[tool,"--version"] for tool in files}
commands["test"] = ["node","--test","task.test.mjs"]
commands["resolve"] = ["apt-get","-s","install","cmake"]
script = Path("task.test.mjs")
script.write_text("""import { test } from 'node:test'
import { strictEqual } from 'node:assert'
import { gzipSync, gunzipSync } from 'node:zlib'
test('roundtrip', () => {
  const text = 'a'.repeat(1024 * 1024)
  strictEqual(gunzipSync(gzipSync(text)).toString(), text)
})
""")
try:
    ref = {}
    for i in range(5):
        order = list(commands)
        for name in order[i:]+order[:i]:
            cache_clear()
            for j in range(4):
                start = time.perf_counter()
                usage = resource.getrusage(resource.RUSAGE_CHILDREN)
                out = subprocess.check_output(commands[name], timeout=60, stdin=subprocess.DEVNULL)
                duration = time.perf_counter()-start
                after = resource.getrusage(resource.RUSAGE_CHILDREN)
                cost = (after.ru_stime+after.ru_utime)-(usage.ru_stime+usage.ru_utime)
                assert out.strip()
                if name == "test":
                    assert b"pass 1" in out and b"fail 0" in out
                else:
                    assert ref.setdefault(name,out) == out
                emit(name=name, trial=i, warm=j, wall_ms=round(1000*duration,3), cpu_ms=round(1000*cost,3),
                     block_reads=after.ru_inblock-usage.ru_inblock,
                     digest=hashlib.sha256(out).hexdigest() if name!="test" else None)
finally:
    script.unlink()

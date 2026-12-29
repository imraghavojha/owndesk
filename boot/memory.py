"""Run four clean builds inside a fresh, memory-limited cgroup."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib, json, os, re, statistics, subprocess as sp, sys, time

root = Path.cwd()
group = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::")[1].lstrip("/")
mode, block, limit = sys.argv[1:]
assert mode in ("parallel", "compressed", "single", "lock")
assert int((group / "memory.max").read_text()) == int(limit) * 2**20
assert (Path("/sys/module/zswap/parameters/enabled").read_text().strip() == "Y") == (mode == "compressed")


def number(name):
    file = group / name
    return int(file.read_text()) if file.exists() else 0


def counter(path, key):
    for line in Path(path).read_text().splitlines():
        k, value, *_ = line.split()
        if k == key:
            return int(value)
    return 0


def vm():
    return {k: counter("/proc/vmstat", k) for k in ("pswpin", "pswpout", "zswpin", "zswpout", "zswpwb")}


def run(*cmd):
    p = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=220)
    if p.returncode:
        print(p.stdout[-1400:].decode(errors="replace"), file=sys.stderr, flush=True)
        raise RuntimeError(p.returncode)
    return p.stdout


def build(n):
    d = root / ("build-" + str(n))
    cmd = ["cmake", "--build", d, "-j", "1" if mode == "single" else "2", "--target", "format-test"]
    if mode == "lock":
        cmd[:0] = ["flock", root / "build.lock"]
    run(*cmd)
    binary = d / "bin/format-test"
    report = run(binary, "--gtest_color=no")
    passed = int(re.search(rb"\[\s+PASSED\s+\] (\d+) tests?", report)[1])
    assert passed >= 120
    end = round(time.monotonic() - started, 4)
    return dict(seconds=end, passed=passed, sha256=hashlib.sha256(binary.read_bytes()).hexdigest())


def tool():
    # A read-only status and a real search, each with a known answer.
    status = run("git", "-C", "fmt", "--no-optional-locks", "status", "--porcelain")
    found = run("rg", "-nF", "format_to", "fmt/include")
    assert not status and len(found) > 100
    return hashlib.sha256(b"\n".join(sorted(found.splitlines()))).digest()


expected = tool()
swaps = vm()
delay = []
swap = compressed = 0
before = counter(group / "cpu.stat", "usage_usec")
started = time.monotonic()
with ThreadPoolExecutor(4) as pool:
    jobs = [pool.submit(build, i) for i in range(4)]
    probe = started
    while not all(job.done() for job in jobs):
        now = time.monotonic()
        if now >= probe:
            assert tool() == expected
            delay.append(round(1000 * (time.monotonic() - now), 3))
            probe = now + .5
        swap = max(swap, number("memory.swap.current"))
        compressed = max(compressed, number("memory.zswap.current"))
        time.sleep(.05)
    clients = [job.result() for job in jobs]

cpu = (counter(group / "cpu.stat", "usage_usec") - before) / 1e6
counts = {k: v - swaps[k] for k, v in vm().items()}
times = [job["seconds"] for job in clients]
assert counter(group / "memory.events", "oom_kill") == 0
assert len(delay) >= 2
print(json.dumps(dict(block=int(block), mode=mode, limit_mib=int(limit),
    first=min(times), last=max(times), cpu=cpu, clients=clients,
    avg=round(statistics.mean(times), 4), peak=number("memory.peak"),
    swap=max(swap, number("memory.swap.peak")), zswap=compressed, vm=counts,
    probes=len(delay), p50_ms=statistics.median(delay),
    p90_ms=round(statistics.quantiles(delay,n=10,method="inclusive")[-1],3), max_ms=max(delay),
    verified=True)), flush=True)

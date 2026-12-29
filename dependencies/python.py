"""Time fresh local venvs and uv's shared overlay on the same pinned test suite."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib, itertools, json, os, shutil, subprocess, sys, time
import xml.etree.ElementTree as ET

clock = time.monotonic
digest = "8deafdffc6bfb010e732a1c7cff36b53b88fedab9c24f23aaac3dad75609ee77"
requirements = Path(__file__).resolve().with_name("test.lock")
python = sys.executable
uv = shutil.which("uv")
probe = """
import time
from pathlib import Path
Path('start').write_text(str(time.monotonic()))
import json, pytest, sys
result = pytest.main(['-q', 'tests/test_basic.py', '--junit-xml=report.xml', '--tb=short'])
assert Path(sys.modules['flask'].__file__).resolve() == Path.cwd() / 'src/flask/__init__.py'
p = Path(pytest.__file__)
Path('env.json').write_text(json.dumps([str(p), p.stat().st_nlink]))
sys.exit(result)
"""


def invoke(cwd, *cmd, env=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=90, check=True)


def run(path, cache, mode):
    env = dict(PATH=os.environ["PATH"], HOME=os.environ["HOME"], UV_CACHE_DIR=str(cache),
               UV_NO_CONFIG="1", UV_PYTHON_DOWNLOADS="never", UV_OFFLINE="1", PYTHONPATH=str(path / "src"))
    start = clock()
    if mode == "run":
        command = [uv, "run", "--isolated", "--no-project", "--python", python,
                   "--with-requirements", str(requirements), "python"]
    else:
        command = [path / ".venv/bin/python"]
        invoke(path, uv, "venv", "--python", python, ".venv", env=env)
        if mode == "clone":
            env["UV_LINK_MODE"] = "clone"
        invoke(path, uv, "pip", "sync", "--python", command[0], requirements, env=env)
    result = []
    for i in range(2):
        if i:
            start = clock()
        invoke(path, *command, "-c", probe, env=env)
        end = clock()
        result.append([start, float((path / "start").read_text()), end])
        root = ET.parse(path / "report.xml")
        cases = root.findall(".//testcase")
        outcome = "\n".join(sorted(node.get("classname")+"."+node.get("name") for node in cases))
        assert len(cases) == 130 and not any(len(c) for c in cases)
        assert hashlib.sha256(outcome.encode()).hexdigest() == digest
        (path / "report.xml").unlink()
    location, links = json.loads((path / "env.json").read_text())
    assert Path(location).is_relative_to(cache if mode == "run" else path / ".venv")
    return result, os.stat(location).st_ino, links


def available(path):
    invoke(path, "sync", "-f", path)
    v = os.statvfs(path)
    return v.f_bfree * v.f_frsize


def cpu():
    return sum(os.times()[:4])


def emit(**fields):
    print(json.dumps(fields), flush=True)


def prepare(volume):
    cache = volume / "cache"
    before = available(volume)
    start = clock()
    env = dict(PATH=os.environ["PATH"], HOME=os.environ["HOME"], UV_CACHE_DIR=str(cache), UV_NO_CONFIG="1",
               UV_PYTHON_DOWNLOADS="never")
    invoke(volume, uv, "venv", "--python", python, "prime", env=env)
    invoke(volume, uv, "pip", "sync", "--python", volume / "prime/bin/python", requirements, env=env)
    shutil.rmtree(volume / "prime")
    primed = clock() - start
    disk = before - available(volume)
    start = clock()
    invoke(volume, uv, "run", "--isolated", "--no-project", "--python", python,
           "--with-requirements", requirements, "python", "-c", "import pytest", env=env)
    emit(fs=volume.name, prime_s=round(primed, 4),
         overlay_s=round(clock()-start, 4), wheel_bytes=disk, overlay_bytes=before-available(volume)-disk)


def trial(source, base, kind, mode, n, idx):
    volume = base / kind.split("-")[0]
    paths = [volume / f"tree{i}" for i in range(n)]
    for folder in paths:
        assert not folder.exists()
        if kind == "btrfs-subvolume":
            invoke(volume, "btrfs", "subvolume", "create", folder)
        shutil.copytree(source, folder, ignore=shutil.ignore_patterns(".git"), dirs_exist_ok=True)
    before = available(volume)
    begin = cpu()
    with ThreadPoolExecutor(n) as pool:
        values = list(pool.map(lambda p: run(p, volume / "cache", mode), paths))
    consumed = cpu() - begin
    used = before - available(volume)
    timings = [v[0] for v in values]
    first = min(ts[0][0] for ts in timings)
    complete = max(ts[1][2] for ts in timings)
    cg = Path("/sys/fs/cgroup") / Path(Path("/proc/self/cgroup").read_text().strip().split("::")[1]).relative_to("/")
    peak = int((cg / "memory.peak").read_text()) if (cg / "memory.peak").is_file() else None
    emit(fs=kind, arm=mode, agents=n, trial=idx, verified=n*260, cpu_s=round(consumed, 3),
         startup_s=round(max(ts[0][1] for ts in timings)-first, 5),
         first_s=round(max(ts[0][2] for ts in timings)-first, 5),
         total_s=round(complete-first, 5), extra_bytes=used, linked=all(v[2] > 1 for v in values),
         distinct=len({v[1] for v in values}), peak_bytes=peak)
    for folder in paths:
        if kind == "btrfs-subvolume":
            invoke(volume, "btrfs", "subvolume", "delete", folder)
        else:
            shutil.rmtree(folder)
    if kind == "btrfs-subvolume":
        invoke(volume, "btrfs", "subvolume", "sync", volume)


def schedule():
    kinds = ["xfs", "btrfs", "btrfs-subvolume", "ext4"]
    for i, order in enumerate(itertools.permutations(("default", "clone", "run"))):
        for n in ([1, 4] if i % 2 == 0 else [4, 1]):
            for kind in kinds[i%4:] + kinds[:i%4]:
                for mode in order:
                    print(kind, mode, n, i)


if __name__ == "__main__":
    try:
        if sys.argv[1] == "prepare":
            prepare(Path(sys.argv[2]).resolve())
        elif sys.argv[1] == "schedule":
            schedule()
        else:
            _, source, base, kind, mode, count, trial_id = sys.argv
            trial(Path(source).resolve(), Path(base).resolve(), kind, mode, int(count), int(trial_id))
    except subprocess.CalledProcessError as e:
        print(e.stdout[-1000:], e.stderr[-1000:], file=sys.stderr)
        raise

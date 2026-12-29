"""Within-guest crossover. Only run in the disposable upstream VM test."""
from hashlib import sha256
from itertools import permutations
import json, os, shutil, socket, subprocess, tempfile
from pathlib import Path
from types import SimpleNamespace

import trial


def write(path, payload):
    subprocess.run(["sudo", "-n", "tee", str(path)], input=payload, check=True, stdout=subprocess.DEVNULL)
    assert path.read_bytes() == payload


assert socket.gethostname() == "t3os-vm" and os.environ["USER"] == "tester"
config = Path("/etc/codex/managed_config.toml")
hook = Path("/usr/local/lib/t3os/agent-shell.sh")
cli = Path("/usr/local/bin/t3os")
cfg, shell, base = (p.read_bytes() for p in (config, hook, cli))
assert sha256(shell).hexdigest() == trial.replay.HOOK_SHA256
assert sha256(base).hexdigest() == "fc9c0ddc84fc0311403d148707a48a45fc73af073b9deaa1c2c9204fe6971ed9"
full = Path("/etc/t3os/AGENTS.md").read_text()
stock = full.split("\n# Shell and code\n")[0]
assert sha256(stock.encode()).hexdigest() == "be39ec81b470e40b46214b04bf5043b0be1001dc17f698bca5b8640b0fc2f204"
assert cfg.count(json.dumps(full).encode()) == 1
upstream = cfg.replace(json.dumps(full).encode(), json.dumps(stock).encode())
fast = Path("tuned/lib/t3os/agent-shell.sh").read_bytes()
lazy = Path("tuned/bin/t3os").read_bytes()
assert sha256(fast).hexdigest() == "ba00a4daeab0e34e745302f5e81b3bd2ae5e4f63fb2c8d848bc3a0598ebee9b5"
assert sha256(lazy).hexdigest() == "5a34c5a54c5bba938ca44a11840aa210689e2121e7465dc5b30f192362515a70"
profiles = {"stock": (upstream, shell, base), "own": (cfg, shell, base), "tuned": (cfg, fast, lazy)}
cache = Path(".cache/t3os/notice.json")
assert "asked" in json.loads((Path.home() / cache).read_text())
orders = list(permutations(profiles))
try:
    for r in range(6):
        for task in (["coding", "analysis"] if r % 2 == 0 else ["analysis", "coding"]):
            for n in ([1, 4] if r % 2 == 0 else [4, 1]):
                for group in ([False, True] if r % 3 else [True, False]):
                    order = orders[(r + n + int(group) + (task == "coding")) % 6]
                    for i, name in enumerate(order):
                        for path, data in zip((config, hook, cli), profiles[name]):
                            write(path, data)
                        with tempfile.TemporaryDirectory(dir=Path.home()) as d:
                            folder = Path(d)
                            (folder / cache).parent.mkdir(parents=True)
                            shutil.copyfile(Path.home() / cache, folder / cache)
                            args = SimpleNamespace(task=task, agents=n, profile="shell", seed=6000+50*r+n,
                                                   group=group, sandbox="workspace-write" if task=="coding" else "read-only")
                            result = trial.cohort(folder, hook, args)
                            calls = [c for t in result["turns"] for s in t["sessions"] for c in s["calls"]]
                            assert len(calls) == n*(3 if group else 12) and all(c["ok"] for c in calls)
                            result.update(verified=12*n, trial=r, variant=name, position=i)
                            print(json.dumps(result), flush=True)
finally:
    for path, data in zip((config, hook, cli), profiles["own"]):
        write(path, data)

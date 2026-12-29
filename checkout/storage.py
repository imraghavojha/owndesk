"""Compare complete disposable worktrees with a pristine, commit-specific copy."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from checkout import ENV, git, report, cpu
import argparse, os, shutil, subprocess, time

clock = time.perf_counter


def invoke(*argv):
    subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=150, check=True)


def available(base):
    invoke("sync", "-f", base)
    v = os.statvfs(base)
    return v.f_bfree * v.f_frsize


def prepare(source, base, workers):
    fs = base.name
    repo, seed = base / "objects.git", base / "clean"
    git(base, "clone", "--quiet", "--bare", "--no-hardlinks", "--no-tags", source, repo)
    expected = git(repo, "rev-parse", "HEAD^{tree}")
    report(fs=fs, source=expected.decode().strip(),
           files=git(repo, "ls-tree", "-rz", "--name-only", "HEAD").count(b"\0"))
    if workers or fs == "ext4":
        return expected
    initial = available(base)
    cost, start = cpu(), clock()
    if fs == "btrfs":
        invoke("btrfs", "subvolume", "create", seed)
    else:
        seed.mkdir()
    fresh = dict(ENV, GIT_INDEX_FILE=str(base / "seed.index"), GIT_WORK_TREE=str(seed))
    git(repo, "-c", "checkout.workers=0", "read-tree", "--reset", "-u", "HEAD", env=fresh)
    ready, amount = clock(), cpu() - cost
    used = initial - available(base)
    assert git(repo, "write-tree", env=fresh) == expected
    assert (seed / "README.md").is_file() and not (seed / ".git").exists()
    report(fs=fs, prepare_s=round(ready - start, 4), cpu_s=round(amount, 4), extra_bytes=used)
    return expected


def measure(base, expected, arm, n, trial, pool):
    fs = base.name
    repo, seed = base / "objects.git", base / "clean"
    paths = [base / f"work-{i}" for i in range(n)]

    def create(path):
        t = clock()
        args = ["-c", "checkout.workers=0", "worktree", "add", "-q", "--detach"]
        if arm == "stock":
            git(repo, *args[2:], path, "HEAD")
        elif arm == "git":
            git(repo, *args, path, "HEAD")
        else:
            git(repo, *args, "--no-checkout", path, "HEAD")
            if fs == "btrfs":
                stub = path.with_suffix(".stub")
                path.rename(stub)
                invoke("btrfs", "subvolume", "snapshot", seed, path)
                shutil.move(stub / ".git", path / ".git")
                stub.rmdir()
            else:
                invoke("cp", "-a", "--reflink=always", str(seed) + "/.", path)
            git(path, "reset", "--mixed", "--quiet", "HEAD")
        ready = clock()
        assert git(path, "status", "--porcelain") == b""
        return [round(ready - t, 4), round(clock() - ready, 4)]

    initial = available(base)
    before, start = cpu(), clock()
    times = list(pool.map(create, paths))
    wall, total = clock() - start, cpu() - before
    used = initial - available(base)
    synced = clock() - start
    original = git(repo, "show", "HEAD:README.md")
    for path in paths:
        assert git(path, "write-tree") == expected
        fresh = dict(ENV, GIT_INDEX_FILE=str(base / "verify.index"))
        git(path, "add", "-f", "--", ".", env=fresh)
        assert git(path, "write-tree", env=fresh) == expected
        (base / "verify.index").unlink()
        with (path / "README.md").open("ab") as f:
            f.write(path.name.encode())
        git(path, "add", "--", "README.md")
    for path in paths:
        assert git(path, "show", ":README.md") == original + path.name.encode()
        assert (path / "README.md").read_bytes() == original + path.name.encode()
    if arm == "copy":
        assert (seed / "README.md").read_bytes() == original
    start = clock()
    if fs == "btrfs" and arm == "copy":
        invoke("btrfs", "subvolume", "delete", *paths)
        git(repo, "worktree", "prune", "--expire=now")
        invoke("sudo", "-n", "btrfs", "subvolume", "sync", base)
    else:
        for path in paths:
            git(repo, "worktree", "remove", "--force", path)
    assert not any(p.exists() for p in paths)
    report(fs=fs, arm=arm, agents=n, trial=trial, ready_s=round(wall, 4), synced_s=round(synced, 4),
           cpu_s=round(total, 4), extra_bytes=used, per_tree_s=times, cleanup_s=round(clock()-start, 4), verified=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("storage", type=Path)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--workers", action="store_true", help="compare stock Git with automatic workers instead of cloning a seed")
    args = parser.parse_args()
    volumes = [args.storage.resolve() / fs for fs in ("xfs", "btrfs", "ext4")]
    assert all(v.is_mount() and v.owner() == os.environ["USER"] for v in volumes)
    hashes = {v: prepare(args.source.resolve(), v, args.workers) for v in volumes}
    assert len(set(hashes.values())) == 1
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i in range(args.rounds):
            order = ["git", "stock" if args.workers else "copy"]
            if i % 4 in (1, 2):
                order.reverse()
            for n in ([1, 4] if i % 2 == 0 else [4, 1]):
                for base in (volumes[i%3:] + volumes[:i%3]):
                    for arm in (order if args.workers or base.name != "ext4" else ["git"]):
                        measure(base, hashes[base], arm, n, i, pool)

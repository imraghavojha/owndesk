"""Compare native, sandboxed edits from one unchanging standalone T3 Code clone."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import time

clock = time.perf_counter
source = Path.home() / "code"
module = ".github/scripts/stage-preview-bundle.py"
suite = ".github/scripts/stage-preview-bundle.test.py"
scope = ".github/scripts"
extract = "extract" in sys.argv[1:]
partial = "paths" in sys.argv[1:]
selection = partial or extract or "selection" in sys.argv[1:]
stages = selection or "stages" in sys.argv[1:]
verify_export = stages or "handoff" in sys.argv[1:] or "duel" in sys.argv[1:]

# An error message should identify which required files are missing. Exercise the
# real upstream unit suite plus a new assertion, with a different label per worker.
edit = r"""
set -euo pipefail
test ! -w .git && test -w "$1" || exit 7
status=$(git --no-optional-locks status --porcelain)
test -z "$status"
grep -q 'missing required entry points' "$1"
sed -i "/^    def test_requires_entry_points/,/^    def test_bounds/ s@with self.assertRaises(ValueError):@with self.assertRaisesRegex(ValueError, '$3.*main[.]cjs'):@" "$2"
if python3 -B "$2" > .result 2>&1; then exit 1; fi
grep -q 'FAILED (failures=1)' .result
rm .result
sed -i "s@\"Preview bundle is missing required entry points\"@\"$3 missing \" + \", \".join(sorted(REQUIRED_FILES - files))@" "$1"
if [[ $4 == local ]]; then
    agent-check 'git --no-optional-locks diff --check' "python3 -B $2"
elif [[ $4 == gitfull || $4 == gitcone ]]; then
    # Same clean validation using ordinary Git in both guests. These two
    # edits touch only known tracked files and need no untracked input.
    d=$(mktemp -d)
    trap 'rm -rf -- "$d"' EXIT
    git --no-optional-locks diff --binary -- "$1" "$2" > "$d/change"
    git clone -q --no-checkout --shared . "$d/review"
    (
        cd "$d/review"
        if [[ $4 == gitcone ]]; then git sparse-checkout set --cone -- "$5"; fi
        git checkout -qf --detach HEAD
        git apply --index ../change
        git diff --cached --check
        git diff --cached --binary | cmp - ../change
        python3 -B "$2"
    )
    cat "$d/change" > result.patch
    git --no-optional-locks diff --cached --quiet
else
    args=()
    if [[ $4 == targeted ]]; then args=(--scope "$5"); fi
    agent-check "${args[@]}" --files "$1" "$2" -- 'git diff --cached --check' "python3 -B $2" > result.patch
    test -s result.patch
    git --no-optional-locks diff --cached --quiet
fi
"""

def run(cwd, *args, **kwargs):
    return sp.check_output(args, cwd=cwd, text=True, timeout=240, **kwargs).removesuffix("\n")

def git(cwd, *args, **kwargs):
    return run(cwd, "git", *args, **kwargs)

def batch(root, seed, mode, count, trial):
    def work(i):
        state = root / ("agent-" + str(i))
        tree = state / "repo"
        state.mkdir(mode=0o700)
        begin = clock()
        if stages and mode != "gitcone":
            dirs = [scope] if selection or mode in ("current", "review") else [scope, ".agents", ".codex"]
            run(seed, "owndesk", "--worktree", tree, *dirs)
        elif mode in ("worktree", "full", "gitfull"):
            git(seed, "worktree", "add", "--quiet", "--detach", tree, "HEAD")
        elif mode in ("targeted", "limited", "gitcone"):
            git(seed, "worktree", "add", "--quiet", "--no-checkout", "--detach", tree, "HEAD")
            git(tree, "sparse-checkout", "set", "--cone", "--no-sparse-index", "--", scope)
            git(tree, "read-tree", "-mu", "HEAD")
        elif mode == "copy":
            run(seed, "owndesk", "--copy", state / "view", "true")
            tree = state / "view/repo"
        elif mode == "snapshot":
            run(seed, "btrfs", "subvolume", "snapshot", seed, tree)
        elif mode == "sparse":
            git(seed, "clone", "-q", "--no-checkout", "--shared", seed, tree)
            git(tree, "sparse-checkout", "set", "--cone", "--", scope)
            git(tree, "checkout", "-q", "--detach", "HEAD")
        elif mode == "fuse":
            for part in ("repo", "upper", "work"):
                (state / part).mkdir()
            opts = f"lowerdir={seed},upperdir={state}/upper,workdir={state}/work"
            sp.run(["fuse-overlayfs", "-o", opts, tree], cwd=state, stdout=sp.DEVNULL, timeout=30, check=True)
        else:
            raise ValueError(mode)
        created = clock()
        label = "worker-" + str(i)
        scratch = state / "scratch"
        scratch.mkdir()
        test_mode = "targeted" if stages and mode != "gitcone" else mode
        answer = run(tree, "codex", "sandbox", "-c", 'sandbox_mode="workspace-write"',
                     "--", "bash", "-c", edit, "--", module, suite, label, test_mode if verify_export else "local",
                     scope, env=dict(os.environ, TMPDIR=str(scratch)))
        if verify_export:
            assert answer == ""
        else:
            assert sorted(answer.splitlines()) == ["PASS 1", "PASS 2"], answer
        git(tree, "add", "--", module, suite)
        assert sorted(git(tree, "diff", "--cached", "--name-only").splitlines()) == sorted([module, suite])
        expected = git(tree, "write-tree")
        patch = git(tree, "diff", "--cached", "--binary") + "\n"
        if verify_export:
            assert (tree / "result.patch").read_bytes() == patch.encode()
            assert not any(scratch.glob("tmp.*/review"))
        checked = clock()
        assert label in patch
        return tree, expected, patch, created - begin, checked - begin

    def verify(result):
        tree, expected, patch, _, _ = result
        objects = tree.parent / "check-objects"
        objects.mkdir()
        env = dict(os.environ, GIT_INDEX_FILE=str(tree.parent / "verify"),
                   GIT_OBJECT_DIRECTORY=str(objects), GIT_ALTERNATE_OBJECT_DIRECTORIES=str(seed / ".git/objects"))
        git(seed, "read-tree", "HEAD", env=env)
        git(seed, "apply", "--cached", "-", input=patch, env=env)
        assert git(seed, "write-tree", env=env) == expected
        assert git(tree, "write-tree") == expected

    def clean(result):
        tree = result[0]
        if stages or mode in ("worktree", "full", "limited", "targeted", "gitfull", "gitcone"):
            git(seed, "worktree", "remove", "--force", tree)
        if mode == "snapshot":
            run(seed, "btrfs", "subvolume", "delete", tree)
        if mode == "fuse":
            run(seed, "fusermount3", "-u", tree)

    def usage():
        run(root, "sync", "-f", ".")
        return shutil.disk_usage(root).used

    with ThreadPoolExecutor(count) as pool:
        before = usage()
        start = clock()
        group = list(pool.map(work, range(count)))
        done = clock()
        disk = usage() - before
        assert len({r[1] for r in group}) == count
        list(pool.map(verify, group))
        assert git(seed, "status", "--porcelain") == ""
        start_clean = clock()
        if stages:
            for result in group:
                clean(result)
        else:
            list(pool.map(clean, group))
        for i in range(count):
            shutil.rmtree(root / ("agent-" + str(i)))
        if mode == "snapshot":
            run(seed, "sudo", "btrfs", "subvolume", "sync", root)
        usage()
        print(json.dumps(dict(filesystem=root.name, mode=mode, n=count, trial=trial,
                              ready_s=[r[3] for r in group], patch_s=[r[4] for r in group],
                              total_s=done-start, cleanup_s=clock()-start_clean, disk=disk,
                              trees=[r[1] for r in group])), flush=True)

def main():
    if stages:
        assert len(git(source, "ls-files").splitlines()) == 41725
        root = source.parent / "checkouts"
        root.mkdir()
        modes = (["gitcone", "current", "dense", "selected"] if selection else
                 ["gitcone", "current", "context", "editor", "review", "both"])
        if extract:
            modes = ["gitcone", "current", "narrow", "reset"]
        if partial:
            modes = ["gitcone", "current", "attributes", "slices"]
        path = os.environ["PATH"]
        for trial in range(4):
            for n in ([1, 4] if trial % 2 == 0 else [4, 1]):
                for mode in (modes if trial in (0, 3) else reversed(modes)):
                    os.environ["PATH"] = str(Path.home() / "choices" / mode) + ":" + path
                    batch(root, source, mode, n, trial)
        return
    if "duel" in sys.argv[1:]:
        import tempfile
        assert len(git(source, "ls-files").splitlines()) == 41725
        modes = ["gitfull", "gitcone"]
        if "own" in sys.argv[1:]:
            modes.append("targeted")
        with tempfile.TemporaryDirectory(dir=Path.home()) as d:
            root = Path(d) / "checkout"
            root.mkdir()
            for trial in range(2):
                for n in ([1, 4] if trial == 0 else [4, 1]):
                    for mode in (modes if trial == 0 else reversed(modes)):
                        print(n, mode, trial, file=sys.stderr, flush=True)
                        batch(root, source, mode, n, trial)
        return
    volumes = ["ext4", "xfs", "btrfs"]
    for fs in volumes:
        root = Path("/mnt") / fs
        seed = root / "source"
        if fs == "btrfs":
            run(root, "btrfs", "subvolume", "create", seed)
        git(root, "clone", "-q", "--no-hardlinks", source, seed)
        assert len(git(seed, "ls-files").splitlines()) == 41725
        assert not git(seed, "status", "--porcelain")
        if verify_export:
            assert git(seed, "rev-parse", "--is-shallow-repository") == "true"
            # Avoid racing four first-time Git config migrations.
            git(seed, "config", "extensions.worktreeConfig", "true")
        assert "missing required entry points" in (seed / module).read_text()
    for trial in range(2):
        for fs in (volumes if trial == 0 else reversed(volumes)):
            root = Path("/mnt") / fs
            modes = ["worktree", "copy", "sparse"]
            if fs == "btrfs":
                modes.insert(1, "snapshot")
            if fs == "ext4":
                modes.append("fuse")
            if verify_export:
                modes = ["full", "limited", "targeted"]
            for n in ([1, 4] if trial == 0 else [4, 1]):
                for mode in (modes if trial == 0 else reversed(modes)):
                    print(fs, n, mode, trial, file=sys.stderr, flush=True)
                    try:
                        batch(root, root / "source", mode, n, trial)
                    except Exception as e:
                        if mode != "fuse":
                            raise
                        print(json.dumps(dict(filesystem=fs, n=n, trial=trial, mode=mode, error=type(e).__name__)), flush=True)
                        for state in root.glob("agent-*"):
                            if os.path.ismount(state / "repo"):
                                run(root, "fusermount3", "-u", state / "repo")
                            assert not os.path.ismount(state / "repo")
                            shutil.rmtree(state)
            run(root, "sudo", "fstrim", root)

if __name__ == "__main__":
    main()

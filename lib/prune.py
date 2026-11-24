"""Retire inactive desktop profiles while preserving state and recorded evidence."""

import argparse
import fcntl
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time


def old_tree(path, cutoff):
    info = path.lstat()
    if info.st_mtime >= cutoff:
        return False
    return not stat.S_ISDIR(info.st_mode) or all(old_tree(child, cutoff) for child in path.iterdir())


def prune(root, runtime, days, dry_run):
    cutoff = time.time() - days * 86400
    count = 0
    root = root.resolve()
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), DBUS_SESSION_BUS_ADDRESS=f"unix:path={runtime}/bus")
    for path in sorted(root.iterdir()) if root.is_dir() else ():
        if not re.fullmatch("[a-f0-9]{12}", path.name) or path.is_symlink() or not path.is_dir():
            continue
        lease = runtime / f"agent-desktop-{path.name}" / "lease"
        if os.path.lexists(lease):
            continue
        if path.stat().st_mtime >= cutoff:
            continue
        # Serialize the final tree, lease and unit checks with allocation and stop.
        with (runtime / "agent-desktops.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if path.is_symlink() or not path.is_dir() or os.path.lexists(lease):
                continue
            mounts = [Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), line.split()[4]))
                      for line in Path("/proc/self/mountinfo").read_text().splitlines()]
            if any(mount.is_relative_to(path) for mount in mounts):
                continue
            active = subprocess.check_output(["systemctl", "--user", "show", "-p", "ActiveState",
                                              "--value", f"agent-desktop@{path.name}.service"], env=env, text=True)
            if active.strip() not in ("inactive", "failed") or not old_tree(path, cutoff):
                continue
            if not dry_run:
                shutil.rmtree(path)
            print(path)
            count += 1
    print(f"{'Would remove' if dry_run else 'Removed'} {count} profile(s).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="agent-desktop prune", description=__doc__)
    parser.add_argument("--days", type=int, default=os.environ.get("AGENT_DESKTOP_PROFILE_DAYS", "7"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.days <= 365000:
        parser.error("--days must be between 0 and 365000")
    prune(Path.home() / ".local/share/agent-desktop", Path(f"/run/user/{os.getuid()}"), args.days, args.dry_run)

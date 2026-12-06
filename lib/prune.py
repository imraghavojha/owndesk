"""Retire inactive desktop profiles and clear the Chrome caches of stopped ones.

State and recorded evidence live elsewhere and are kept."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
from tempfile import mkdtemp
import time

# lib/common.sh names the login desktop. Its Chrome profile seeds every new desktop.
LOGIN_TOKEN = hashlib.sha256(b"owndesk-login").hexdigest()[:12]
# Caches and downloaded components under a Chrome user data directory. They are
# most of a profile's size and hold no sign-ins or site data.
CACHES = ("component_crx_cache", "optimization_guide_model_store", "WasmTtsEngine", "OnDeviceHeadSuggestModel",
          "GrShaderCache", "ShaderCache", "GraphiteDawnCache",
          "*/Cache", "*/Code Cache", "*/GPUCache", "*/DawnGraphiteCache", "*/DawnWebGPUCache")


def old_tree(path, cutoff):
    info = path.lstat()
    if info.st_mtime >= cutoff:
        return False
    return not stat.S_ISDIR(info.st_mode) or all(old_tree(child, cutoff) for child in path.iterdir())


def has_mount(path):
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        mount = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), line.split()[4])
        if Path(mount).is_relative_to(path):
            return True
    return False


def prune(root, runtime, days, dry_run):
    cutoff = time.time() - days * 86400
    count = cleared = 0
    root = root.resolve()
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), DBUS_SESSION_BUS_ADDRESS=f"unix:path={runtime}/bus")
    if not dry_run and root.is_dir():
        # Finish deletions an earlier run detached but could not complete.
        for leftover in root.glob(".prune-*"):
            if leftover.is_dir() and not leftover.is_symlink():
                shutil.rmtree(leftover, ignore_errors=True)
    for path in sorted(root.iterdir()) if root.is_dir() else ():
        if not re.fullmatch("[a-f0-9]{12}", path.name) or path.is_symlink() or not path.is_dir():
            continue
        if path.name == LOGIN_TOKEN:
            continue
        lease = runtime / f"agent-desktop-{path.name}" / "lease"
        if os.path.lexists(lease) or has_mount(path):
            continue
        try:
            original = path.lstat()
            expired = old_tree(path, cutoff)
            caches = [] if expired else [cache for pattern in CACHES for cache in (path / "chrome").glob(pattern)
                                         if cache.is_dir() and not cache.is_symlink()]
        except FileNotFoundError:
            continue
        if not expired and not caches:
            continue

        # A completed stop touches the profile root. Check for reuse or replacement
        # since the scan, then detach the old tree before a new desktop can start.
        with (runtime / "agent-desktops.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                current = path.lstat()
            except FileNotFoundError:
                continue
            if (not os.path.samestat(original, current) or current.st_ctime_ns != original.st_ctime_ns
                    or os.path.lexists(lease) or has_mount(path)):
                continue
            unit = f"agent-desktop@{path.name}.service"
            status = subprocess.check_output(["systemctl", "--user", "show", "-p", "ActiveState",
                                              "-p", "Job", unit], env=env, text=True).splitlines()
            if "Job=" not in status or not {"ActiveState=inactive", "ActiveState=failed"}.intersection(status):
                continue
            if not dry_run:
                retired = Path(mkdtemp(dir=root, prefix=".prune-"))
                try:
                    if expired:
                        path.replace(retired)
                    for number, cache in enumerate(caches):
                        cache.replace(retired / str(number))
                except OSError:
                    shutil.rmtree(retired, ignore_errors=True)
                    raise
        if not dry_run:
            # A tree that cannot be removed now stays detached and is retried next run.
            shutil.rmtree(retired, ignore_errors=True)
        if expired:
            print(path)
            count += 1
        else:
            cleared += 1
    print(f"{'Would remove' if dry_run else 'Removed'} {count} profile(s) and the caches of {cleared}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="agent-desktop prune", description=__doc__)
    parser.add_argument("--days", type=int, default=os.environ.get("AGENT_DESKTOP_PROFILE_DAYS", "7"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.days <= 365000:
        parser.error("--days must be between 0 and 365000")
    prune(Path.home() / ".local/share/agent-desktop", Path(f"/run/user/{os.getuid()}"), args.days, args.dry_run)

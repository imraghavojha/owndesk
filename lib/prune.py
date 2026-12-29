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
import sys
from tempfile import mkdtemp
import time

# lib/common.sh names the login desktop. Its Chrome profile seeds every new desktop.
LOGIN_TOKEN = hashlib.sha256(b"owndesk-login").hexdigest()[:12]
# Caches and downloaded components in a Chrome user data directory, and caches
# in each of its profiles. They are most of its size and hold no sign-ins or site data.
ROOT_CACHES = ("component_crx_cache", "optimization_guide_model_store", "WasmTtsEngine",
               "OnDeviceHeadSuggestModel", "GrShaderCache", "ShaderCache", "GraphiteDawnCache")
PROFILE_CACHES = ("Cache", "Code Cache", "GPUCache", "DawnGraphiteCache", "DawnWebGPUCache")
# A desktop that restarts soon after it stopped still finds its caches.
CACHE_GRACE = 1800


def real_dir(path):
    return path.is_dir() and not path.is_symlink()


def chrome_caches(chrome):
    """List the cache directories of one Chrome user data directory without following links."""
    if not real_dir(chrome):
        return []
    found = [chrome / name for name in ROOT_CACHES]
    for profile in chrome.iterdir():
        # Chrome keeps a Preferences file in each of its profile directories.
        if real_dir(profile) and (profile / "Preferences").is_file():
            found += [profile / name for name in PROFILE_CACHES]
    return [cache for cache in found if real_dir(cache)]


def old_tree(path, cutoff):
    info = path.lstat()
    if info.st_mtime >= cutoff:
        return False
    return not stat.S_ISDIR(info.st_mode) or all(old_tree(child, cutoff) for child in path.iterdir())


def mounts():
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        mount = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), line.split()[4])
        yield Path(mount)


def has_mount(path):
    return any(point.is_relative_to(path) for point in mounts())


def prune(root, runtime, days, dry_run):
    # The timer and a manual run would remove each other's detached trees.
    with (runtime / "agent-desktop-prune.lock").open("a") as running:
        try:
            fcntl.flock(running, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Another prune is running.")
            return
        sweep(root, runtime, days, dry_run)


def sweep(root, runtime, days, dry_run):
    now = time.time()
    cutoff = now - days * 86400
    count = cleared = failed = 0
    root = root.resolve()
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), DBUS_SESSION_BUS_ADDRESS=f"unix:path={runtime}/bus")
    if not dry_run and root.is_dir():
        # Finish deletions an earlier run detached but could not complete.
        for leftover in root.glob(".prune-*"):
            if leftover.is_dir() and not leftover.is_symlink():
                shutil.rmtree(leftover, ignore_errors=True)
    # Snapshot the mount tree once for the scan. Check again under the
    # allocation lock before detaching any profile or cache.
    protected = {path for point in mounts() for path in (point, *point.parents)}
    for path in sorted(root.iterdir()) if root.is_dir() else ():
        if not re.fullmatch("[a-f0-9]{12}", path.name) or path.is_symlink() or not path.is_dir():
            continue
        if path.name == LOGIN_TOKEN:
            continue
        lease = runtime / f"agent-desktop-{path.name}" / "lease"
        if os.path.lexists(lease) or path in protected:
            continue
        try:
            original = path.lstat()
            expired = old_tree(path, cutoff)
            # A completed stop touches the profile root, so its age is the time since the stop.
            caches = [] if expired or now - original.st_mtime < CACHE_GRACE else chrome_caches(path / "chrome")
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
            error = None
            if not dry_run:
                retired = Path(mkdtemp(dir=root, prefix=".prune-"))
                try:
                    if expired:
                        path.replace(retired)
                    for number, cache in enumerate(caches):
                        cache.replace(retired / str(number))
                except OSError as exc:
                    error = exc
        if not dry_run:
            # A tree that cannot be removed now stays detached and is retried next run.
            shutil.rmtree(retired, ignore_errors=True)
        if error:
            # Report it and keep going, so one profile cannot hold up the rest.
            print(f"Could not prune {path}: {error}", file=sys.stderr)
            failed += 1
        elif expired:
            print(path)
            count += 1
        else:
            cleared += 1
    print(f"{'Would remove' if dry_run else 'Removed'} {count} profile(s) and the caches of {cleared}.")
    if failed:
        sys.exit(f"Could not prune {failed} profile(s).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="agent-desktop prune", description=__doc__)
    parser.add_argument("--days", type=int, default=os.environ.get("AGENT_DESKTOP_PROFILE_DAYS", "7"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.days <= 365000:
        parser.error("--days must be between 0 and 365000")
    prune(Path.home() / ".local/share/agent-desktop", Path(f"/run/user/{os.getuid()}"), args.days, args.dry_run)

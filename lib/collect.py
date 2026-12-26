"""Preview or explicitly detach verified old release directories. Never prune profiles."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host import DEFAULT_PREFIX, ROOT, RUNTIME, UNITS, config_home, space
from releases import NAME, Unsafe, allocation, check_prefix, locked, selector, verify


def references(prefix, runtime, uninstall):
    keep = {}
    # Protect direct pins, pre-upgrade timer links, and live desktop references.
    unit_dir = config_home() / "systemd/user"
    links = [unit_dir / unit for unit in UNITS]
    links.extend(unit_dir.glob("timers.target.wants/agent-desktop-*"))
    links.extend(runtime.glob("agent-desktop-*/config"))
    links.extend(runtime.glob("agent-desktop-*/bin/google-chrome"))
    links.extend(path for path in prefix.iterdir() if path.is_symlink())
    for link in links:
        if link.is_symlink():
            target = link.resolve()
            if target.is_relative_to(prefix) and target != prefix:
                keep[prefix / target.relative_to(prefix).parts[0]] = "referenced"
    for name in ("rollback", "current"):
        target = selector(prefix, name, required=name == "current" and not uninstall)
        if target:
            keep[target] = name
    return keep


def in_use(path):
    if ROOT.is_relative_to(path) or Path.cwd().is_relative_to(path):
        return True
    # A supervisor launched directly, before/without the Python lock protocol.
    # Examine only executable links. Never read argv or process environments.
    binary = path / "mcp/owndesk-mcp"
    for process in Path("/proc").iterdir():
        if process.name.isdigit():
            try:
                if os.readlink(process / "exe") == str(binary):
                    return True
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
    return False


def pinned(path):
    return os.path.lexists(path / ".pin") or os.path.lexists(path.parent / "pins" / path.name)


def detach(path, info, runtime, cutoff, uninstall):
    # Prefix and release locks are already held. Take the allocator only across
    # the final identity checks and atomic detach, never for hashing or deletion.
    with allocation(runtime):
        if (not os.path.samestat(info, path.lstat()) or info.st_ctime_ns != path.lstat().st_ctime_ns
                or path in references(path.parent, runtime, uninstall) or pinned(path)
                or (path / ".complete").stat().st_mtime > cutoff):
            return "changed"
        staging = Path(tempfile.mkdtemp(prefix=".retired-", dir=path.parent))
        retired = staging / path.name
        path.rename(retired)
    # Recheck the exact detached tree. If anything changed, preserve it.
    try:
        if not os.path.samestat(info, retired.lstat()) or pinned(retired):
            raise Unsafe("Detached tree changed.")
        verify(retired)
    except (OSError, Unsafe):
        if not os.path.lexists(path):
            retired.rename(path)
            staging.rmdir()
        return "changed"
    shutil.rmtree(retired)
    staging.rmdir()
    return "removed"


def collect(prefix, runtime, *, apply=False, days=7, uninstall=False):
    """Caller owns the prefix lock. Unknown or pre-manifest trees are never removed."""
    keep = references(prefix, runtime, uninstall)
    cutoff = time.time() - days * 86400
    rows = []
    for path in sorted(prefix.iterdir()):
        if not NAME.fullmatch(path.name):
            continue
        row = {"release": path.name, "reason": "unknown"}
        rows.append(row)
        if path in keep:
            row["reason"] = keep[path]
        elif path.is_symlink() or not path.is_dir():
            continue
        elif pinned(path):
            row["reason"] = "pinned"
        else:
            try:
                # Inventory can read hundreds of MiB. Let an old client connect
                # during that work. Its shared pin wins over the final try-lock.
                with locked(path, shared=True) as initial:
                    try:
                        row["bytes"] = verify(path)
                    except (Unsafe, OSError, RecursionError):
                        continue
                    if (path / ".complete").stat().st_mtime > cutoff:
                        row["reason"] = "recent"
                        continue
                with locked(path) as info:
                    if not os.path.samestat(info, initial) or info.st_ctime_ns != initial.st_ctime_ns:
                        row["reason"] = "changed"
                        continue
                    if in_use(path):
                        row["reason"] = "active"
                        continue
                    if apply:
                        row["reason"] = detach(path, info, runtime, cutoff, uninstall)
                    else:
                        row["reason"] = "would-remove"
            except BlockingIOError:
                row["reason"] = "busy"
    return rows


def main():
    parser = argparse.ArgumentParser(prog="agent-desktop gc", description=__doc__, allow_abbrev=False)
    default = ROOT.parent if (ROOT / ".complete").is_file() else DEFAULT_PREFIX
    parser.add_argument("--prefix", type=Path, default=default)
    parser.add_argument("--days", type=int, default=7)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="show eligible releases only (default)")
    mode.add_argument("--apply", action="store_true", help="remove eligible releases after rechecking")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.days <= 365000:
        parser.error("--days must be between 0 and 365000")
    try:
        prefix = check_prefix(args.prefix)
        with locked(prefix, shared=not args.apply):
            rows = collect(prefix, RUNTIME, apply=args.apply, days=args.days)
        disk = space(prefix)
        if args.json:
            print(json.dumps(dict(schema=1, command="gc", ok=True, apply=args.apply, releases=rows, disk=disk)))
        else:
            print("Apply" if args.apply else "Preview only. Use --apply to remove eligible releases.")
            for row in rows:
                print(row["release"], row["reason"], row.get("bytes", "-"))
            print("Available", disk)
    except (OSError, Unsafe, RuntimeError):
        fix = "Cannot safely collect releases. Check the prefix, selectors, runtime and locks."
        if args.json:
            print(json.dumps(dict(schema=1, command="gc", ok=False, apply=args.apply, fix=fix)))
            sys.exit(1)
        sys.exit(fix)


if __name__ == "__main__":
    main()

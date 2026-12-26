"""Read-only host diagnostics. No desktop verbs, log text or client configuration reads."""
import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host import (CLIENTS, DEFAULT_PREFIX, ROOT, TIMER, UNITS, Report, capacity, config_home,
                  ctl, preflight, run)
from launch import delegated
from releases import Unsafe, check_layout, selector, verify


def same_file(path, target):
    try:
        return path.samefile(target)
    except OSError:
        return False


def diagnose(prefix, clients):
    report = Report("doctor")
    preflight(report, prefix, clients=clients)
    report.check("systemd.delegated", delegated(),
                 "Use agent-desktop scope --new -- CLIENT or register agent-desktop mcp from SSH.", optional=True)
    cap, valid = capacity()
    report.check("pool.capacity", valid, "Set MAX_DESKTOPS to a number from 1 to 8.", detail=cap)
    current = prefix / "current"
    unit_dir = config_home() / "systemd/user"
    valid_release = legacy = False
    try:
        selected = selector(prefix, "current", required=True)
        if (selected / ".complete").stat().st_size == 0 and not os.path.lexists(selected / "lib/releases.py"):
            check_layout(selected, rust=(selected / "mcp/Cargo.toml").exists())
            legacy = True
        else:
            verify(selected)
            valid_release = True
    except (Unsafe, OSError, RecursionError):
        pass
    report.check("release.current", valid_release, (
        "No manifest. Layout only checked. Install a new revision to enable integrity checks."
        if legacy else "Verify the selected release manifest or install a fresh revision."
    ), optional=legacy)
    report.check("systemd.units", all((unit_dir / unit).is_symlink() and
                                      same_file(unit_dir / unit, current / "systemd" / unit)
                                      for unit in UNITS), "Repair the managed unit links with install.sh.")
    active = ctl("is-active", TIMER)
    enabled = ctl("is-enabled", TIMER)
    fragment = ctl("show", "-p", "FragmentPath", "--value", TIMER)
    timer = current / "systemd" / TIMER
    wants = unit_dir / "timers.target.wants" / TIMER
    report.check("systemd.reaper", not active.code and active.out == "active"
                 and not enabled.code and enabled.out == "enabled" and wants.is_symlink()
                 and same_file(wants, timer) and not fragment.code and same_file(Path(fragment.out), timer),
                 "Verify the installed timer and user manager before restarting idle cleanup.")
    mcp = current / "mcp"
    report.check("mcp.supervisor", os.access(mcp / "owndesk-mcp", os.X_OK) and (mcp / "server.py").is_file(),
                 "Rebuild the locked MCP supervisor with install.sh.")
    # No worker import, display connection, browser or conversation.
    imports = valid_release and run([selected / "mcp/.venv/bin/python", "-IB", "-c",
                                     "import tkinter, PIL, Xlib, playwright"]).code == 0
    report.check("mcp.python", imports and (mcp / ".venv/.runtime-ready").is_file(), (
        "Rebuild the Python environment with matching Tk and pinned packages." if valid_release
        else "Skipped Python imports because the installed files could not be verified."
    ), optional=not valid_release)
    return report


def main():
    parser = argparse.ArgumentParser(prog="agent-desktop doctor", description=__doc__, allow_abbrev=False)
    parser.add_argument("--client", choices=CLIENTS, action="append", default=[])
    default = ROOT.parent if (ROOT / ".complete").is_file() else DEFAULT_PREFIX
    parser.add_argument("--prefix", type=Path, default=default)
    fmt = parser.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true")
    fmt.add_argument("--report", action="store_true", help="JSON without host-specific details")
    args = parser.parse_args()
    return diagnose(args.prefix, sorted(set(args.client))).emit(args.json, args.report)


if __name__ == "__main__":
    sys.exit(main())

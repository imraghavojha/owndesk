"""Run one unseeded synthetic desktop and a real stdio tool call, then retire only that session."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import shutil
import signal
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host import DEFAULT_PREFIX, ROOT, RUNTIME, Report, ctl, probe_env, run
from prune import has_mount
from releases import Unsafe, allocation, check_prefix, locked, selector, verify


class Synthetic:
    def __init__(self, home, runtime):
        self.key = "owndesk-smoke-" + uuid.uuid4().hex
        self.token = sha256(self.key.encode()).hexdigest()[:12]
        self.runtime = runtime
        self.folder = runtime / f"agent-desktop-{self.token}"
        self.state = home / ".local/state/agent-desktop" / self.token
        self.data = home / ".local/share/agent-desktop" / self.token
        self.downloads = home / "Downloads/owndesk" / self.token
        self.created = {}
        self.handles = ExitStack()
        self.env = probe_env(self.key)
        for key in ("AGENT_DESKTOP_MAX", "AGENT_DESKTOP_CONFIG"):
            if key in os.environ:
                self.env[key] = os.environ[key]

    def linked(self, release):
        # A PAM login and the user manager may have different XDG settings.
        # Ask about the exact instance that will start, including overrides
        # that could supersede the installed service template.
        result = ctl("show", "-p", "FragmentPath", "--value", f"agent-desktop@{self.token}.service",
                     runtime=self.runtime)
        fragment = Path(result.out)
        return (not result.code and fragment.is_absolute()
                and fragment.samefile(release / "systemd/agent-desktop@.service"))

    def stopped(self):
        result = ctl("show", "-p", "ActiveState,Job", f"agent-desktop@{self.token}.service", runtime=self.runtime)
        lines = result.out.splitlines()
        return (not result.code and "Job=" in lines and
                ("ActiveState=inactive" in lines or "ActiveState=failed" in lines)
                and not os.path.lexists(self.folder))

    def reserve(self):
        with allocation(self.runtime):
            if not self.stopped() or os.path.lexists(f"/tmp/owndesk-{self.token}"):
                raise Unsafe("Already in use.")
            for path in (self.state, self.data, self.downloads):
                if path.parent.is_symlink() or os.path.lexists(path):
                    raise Unsafe("Existing or linked path.")
            for path in (self.state, self.data, self.downloads):
                path.mkdir(mode=0o700, parents=True)
                # An unlinked directory's inode can be reused immediately.
                # Retain the actual directories through stop and cleanup.
                fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
                self.handles.callback(os.close, fd)
                self.created[path] = fd
            # A pre-existing empty Chrome directory also blocks seeding on older services.
            (self.data / "chrome").mkdir(mode=0o700)
            (self.state / "thread-id").write_text(self.key + "\n")

    def cleanup(self, cli, attempted):
        with self.handles:
            return self._cleanup(cli, attempted)

    def _cleanup(self, cli, attempted):
        if attempted and run([cli, "stop"], env=self.env, timeout=35).code:
            return False
        if self.created:
            with allocation(self.runtime):
                if not self.stopped():
                    return False
                remaining = []
                for path, fd in self.created.items():
                    # ExecStopPost already removes the downloads directory when empty.
                    try:
                        current = path.lstat()
                    except FileNotFoundError:
                        if path == self.downloads:
                            continue
                        return False
                    if not os.path.samestat(os.fstat(fd), current) or has_mount(path):
                        return False
                    remaining.append(path)
                if attempted and (self.state / "thread-id").read_text() != self.key + "\n":
                    return False
                # A smoke call never downloads files. Preserve anything unexpected.
                if self.downloads in remaining:
                    if os.listdir(self.created[self.downloads]):
                        return False
                    self.downloads.rmdir()
                    remaining.remove(self.downloads)
                for path in remaining:
                    shutil.rmtree(path)
        return True

    def run(self, cli, report):
        attempted = False
        try:
            self.reserve()
            attempted = True
            result = run([cli, "start"], env=self.env, timeout=60)
            report.check("smoke.desktop", not result.code,
                         "Check free capacity and desktop startup. Smoke never evicts existing desktops.")
            if not result.code:
                result = run(["/usr/bin/python3", "-IBS", ROOT / "lib/mcp_probe.py", "smoke", cli, self.state],
                             env=self.env, timeout=75)
                report.check("smoke.mcp", not result.code,
                             "Check scope launch, private display, cgroup, runtime and MCP registration.")
        except (OSError, Unsafe, KeyboardInterrupt):
            report.check("smoke.reserve", False, "Check user manager and synthetic workspace availability.")
        finally:
            try:
                removed = self.cleanup(cli, attempted)
            except (OSError, Unsafe):
                removed = False
            report.check("smoke.cleanup", removed, "Inspect only the residual owndesk-smoke session locally.")


def interrupted(_signal, _frame):
    raise InterruptedError


def main():
    parser = argparse.ArgumentParser(prog="agent-desktop smoke", description=__doc__)
    parser.add_argument("--json", action="store_true")
    default = ROOT.parent if (ROOT / ".complete").is_file() else DEFAULT_PREFIX
    parser.add_argument("--prefix", type=Path, default=default)
    args = parser.parse_args()
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    report = Report("smoke")
    phase = "prefix"
    try:
        prefix = check_prefix(args.prefix)
        phase = "lock"
        with locked(prefix, shared=True):
            phase = "selector"
            release = selector(prefix, "current", required=True)
            phase = "integrity"
            verify(release)
            phase = "unit"
            session = Synthetic(Path.home(), RUNTIME)
            if not session.linked(release):
                raise Unsafe("Mismatched service.")
            phase = "session"
            session.run(release / "bin/agent-desktop", report)
    except (OSError, Unsafe, RuntimeError):
        report.check("smoke.install", False, "Verify the linked installation and user manager before smoke.",
                     detail=phase)
    return report.emit(args.json)


if __name__ == "__main__":
    sys.exit(main())

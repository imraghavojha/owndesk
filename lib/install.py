"""Select an immutable per-user release. Keep package and client configuration changes explicit."""
import argparse
from contextlib import nullcontext
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect import collect
from host import (CLIENTS, DEFAULT_PREFIX, ROOT, RUNTIME, TIMER, UNITS, Report, config_home, ctl,
                  preflight, probe_env, run)
from register import print_register
from releases import NAME, Unsafe, allocation, check_layout, check_prefix, locked, regular, seal, selector, verify


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, env=dict(os.environ, GIT_NO_REPLACE_OBJECTS="1",
                          GIT_OPTIONAL_LOCKS="0"), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=30, check=True).stdout


def archive(commit):
    return git("archive", "--format=tar", commit, "--", "AGENTS.md", "bin", "lib", "config", "mcp", "systemd")


def verify_legacy(path):
    # Older installers touched an empty marker. Verify the actual deployed
    # sources against this checkout's history. GC never accepts that marker.
    try:
        commit = git("rev-parse", "--verify", path.name + "^{commit}").decode().strip()
        if not commit.startswith(path.name):
            raise Unsafe("Unexpected previous revision.")
        with tarfile.open(fileobj=io.BytesIO(archive(commit))) as source:
            names = source.getnames()
            if "lib/releases.py" in names:
                raise Unsafe("A managed release lost its completion record.")
            check_layout(path, rust="mcp/Cargo.toml" in names)
            for entry in source:
                target = path / entry.name
                if entry.isdir() and target.is_dir() and not target.is_symlink():
                    continue
                if not entry.isfile() or not regular(target):
                    raise Unsafe("Incomplete previous release.")
                expected = source.extractfile(entry).read()
                if entry.name.startswith("systemd/") and entry.name.endswith(".service"):
                    expected = expected.replace(b"%h/.local/lib/owndesk/current", os.fsencode(path.parent / "current"))
                if target.stat().st_size != len(expected) or target.read_bytes() != expected:
                    raise Unsafe("Previous release differs from committed sources.")
    except (subprocess.SubprocessError, tarfile.TarError) as exc:
        raise Unsafe("Use a full checkout containing the previous release to verify it.") from exc


def build(path, commit):
    # The venv needs its final path. An interrupted or failed build has no valid
    # completion record. Only move a directory created by this invocation.
    path.mkdir(mode=0o700)
    created = path.lstat()
    try:
        source = archive(commit)
        subprocess.run(["tar", "-x", "-C", path], input=source, stderr=subprocess.DEVNULL,
                       timeout=30, check=True)
        for unit in (path / "systemd").glob("*.service"):
            unit.write_text(unit.read_text().replace("%h/.local/lib/owndesk/current", str(path.parent / "current")))
        # Compile immutable defaults once. The writable user database stays first.
        config = path / "config"
        defaults = config / "chooser-defaults"
        subprocess.run(["dconf", "compile", defaults, config / "session-config/dconf"],
                       check=True, timeout=10)
        profile = (config / "dconf-profile").read_text()
        (config / "chooser-profile").write_text(profile + f"file-db:{defaults}\n")
        env = dict(os.environ)
        for k, v in dict(CARGO_NET_RETRY="3", CARGO_HTTP_TIMEOUT="30", PIP_RETRIES="3",
                         PIP_TIMEOUT="20", PIP_NO_INPUT="1").items():
            env.setdefault(k, v)
        result = run([path / "mcp/build-venv.sh"], env=env, timeout=900, limit=8 * 1024**2)
        if result.code:
            raise Unsafe("MCP build failed. Check Cargo, pip, disk and network access. Retry from the same revision.")
        seal(path, commit)
    except BaseException:
        if os.path.samestat(created, path.lstat()):
            path.rename(path.with_name(".incomplete-" + uuid.uuid4().hex))
        raise


def identity(path):
    try:
        return tuple((s.st_dev, s.st_ino, s.st_ctime_ns)
                     for s in (path.lstat(), (path / ".complete").lstat()))
    except FileNotFoundError as exc:
        raise Unsafe("Missing or incomplete release. Preserve the tree and install a clean revision.") from exc


def verify_code(path, commit=None):
    initial = identity(path)
    marker = path / ".complete"
    if commit is None and regular(marker) and marker.stat().st_size == 0:
        verify_legacy(path)
    else:
        verify(path, commit=commit)
    if (run([path / "bin/agent-desktop", "--help"]).code or
            run([path / "mcp/.venv/bin/python", "-IB", "-c", "import tkinter, Xlib, PIL, playwright"]).code):
        raise Unsafe("Release CLI or runtime import check failed.")
    discovery = run(["/usr/bin/python3", "-IBS", ROOT / "lib/mcp_probe.py", "discover", path],
                    env=probe_env("owndesk-probe-" + uuid.uuid4().hex), timeout=15)
    if discovery.code:
        raise Unsafe("MCP initialization or single-tool discovery failed. Check the installed supervisor.")
    if initial != identity(path):
        raise Unsafe("Release was replaced while verifying. Retry from a clean checkout.")
    return initial


def replace_link(path, target):
    if os.path.lexists(path) and not path.is_symlink():
        raise Unsafe("A managed link was replaced by a file. Inspect it before retrying.")
    if target is None:
        path.unlink(missing_ok=True)
    else:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        staged = path.with_name(".owndesk-" + uuid.uuid4().hex)
        staged.symlink_to(target)
        try:
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


class Installation:
    def __init__(self, args):
        self.prefix = check_prefix(args.prefix, upgrade=args.action == "install")
        # Match common.sh and GC even when entered via sudo or a stale XDG environment.
        self.runtime = RUNTIME
        self.link = not args.no_link
        self.action = args.action
        self.clients = args.client
        self.units = config_home() / "systemd/user"
        self.paths = {self.units / name: name for name in UNITS}
        self.paths[self.units / "timers.target.wants" / TIMER] = TIMER
        self.commit = self.target = self.verified = None
        if self.action == "install":
            try:
                self.commit = git("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
                short = git("rev-parse", "--short", self.commit).decode().strip()
            except (OSError, subprocess.SubprocessError) as exc:
                raise Unsafe("Install Git and use a full checkout with a committed HEAD.") from exc
            if not NAME.fullmatch(short) or not self.commit.startswith(short):
                raise Unsafe("Invalid Git revision.")
            self.target = self.prefix / short

    def userctl(self, *args):
        result = ctl(*args, runtime=self.runtime, timeout=15)
        if result.code:
            raise Unsafe(f"User manager {args[0]} failed. Check the user bus and timer.")
        return result.out

    def inspect(self):
        current = selector(self.prefix, "current", required=self.action in ("rollback", "verify"))
        previous = selector(self.prefix, "rollback", required=self.action == "rollback")
        if self.action == "rollback":
            self.target = previous
        if self.action == "verify":
            self.target = current
        if self.link:
            for path, name in self.paths.items():
                if not os.path.lexists(path):
                    continue
                if not (path.is_symlink() and current and path.resolve() == (current / "systemd" / name).resolve()):
                    raise Unsafe("Unit or timer belongs to another installation. Check --prefix.")
        elif current and any(p.is_symlink() and p.resolve() == (current / "systemd" / unit).resolve()
                             for p, unit in self.paths.items()):
            raise Unsafe("Do not use --no-link to switch an installation with linked units.")
        return current, previous

    def idle(self):
        patterns = ("agent-desktop-reaper.service", "agent-desktop-handoff@*.service", "agent-desktop@*.service")
        jobs = self.userctl("list-jobs", "--plain", "--no-legend", *patterns)
        active = self.userctl("list-units", "--state=active,activating,reloading,deactivating",
                              "--plain", "--no-legend", *patterns)
        if jobs or active:
            raise Unsafe(f"Stop running desktops before {self.action}. Wait for pending jobs and cleanup to finish.")

    def verify_selection(self):
        current = selector(self.prefix, "current", required=True)
        if not current or current != self.target or identity(current) != self.verified:
            raise Unsafe("Wrong release selected.")
        if self.link:
            if (not all(path.is_symlink() and path.samefile(current / "systemd" / name)
                        for path, name in self.paths.items())
                    or self.userctl("is-active", TIMER) != "active"
                    or self.userctl("is-enabled", TIMER) != "enabled"
                    or not Path(self.userctl("show", "-p", "FragmentPath", "--value", TIMER)).samefile(
                        current / "systemd" / TIMER)):
                raise Unsafe("Installed units or idle timer did not verify.")

    def switch(self, current, previous):
        uninstall = self.action == "uninstall"
        updates = {}
        if uninstall or (current and self.target != current):
            updates[self.prefix / "rollback"] = None if uninstall else current.name
        updates[self.prefix / "current"] = None if uninstall else self.target.name
        if self.link:
            for path, name in self.paths.items():
                updates[path] = None if uninstall else str(self.prefix / "current/systemd" / name)
        before = {p: os.readlink(p) if p.is_symlink() else None for p in updates}
        was_active = False
        if self.link:
            state = ctl("is-active", TIMER, runtime=self.runtime)
            if state.code not in (0, 3, 4):
                raise Unsafe("Could not determine previous reaper state.")
            was_active = state.code == 0
            if was_active and current is None:
                raise Unsafe("Refusing to replace an unrelated running timer.")
        try:
            if was_active:
                self.userctl("stop", TIMER)
            for path, target in updates.items():
                if before[path] != target:
                    replace_link(path, target)
            if self.link:
                self.userctl("daemon-reload")
                if not uninstall:
                    self.userctl("start", TIMER)
            if not uninstall:
                self.verify_selection()
                if current and current != self.target and selector(self.prefix, "rollback") != current:
                    raise Unsafe("Rollback selector did not verify.")
        except BaseException:
            try:
                if self.link:
                    ctl("stop", TIMER, runtime=self.runtime)
                for path, target in before.items():
                    replace_link(path, target)
                if self.link:
                    self.userctl("daemon-reload")
                    if was_active:
                        self.userctl("start", TIMER)
                        self.userctl("is-active", TIMER)
                if self.inspect() != (current, previous):
                    raise Unsafe("Previous selection changed.")
            except (OSError, Unsafe) as failure:
                raise Unsafe("Activation and recovery failed. Inspect selectors and reaper before retrying.") from failure
            raise Unsafe("Activation failed. Restored the previous selection and timer state.") from None

    def execute(self, dry_run):
        if "AGENT_DESKTOP_TOKEN" in os.environ:
            raise Unsafe("Use a login shell outside the private desktop for installation.")
        build_needed = self.action == "install" and not os.path.lexists(self.target)
        if dry_run:
            print("Dry run.", self.action, self.commit or "", "with user units" if self.link else "without unit links")
            print("Clients", ", ".join(self.clients) or "none", "(print instructions only)")
            if build_needed:
                print("Would build locked Cargo and pinned Python dependencies.")
            if self.prefix.exists() and self.prefix.stat().st_mode & 0o022:
                print("Would restrict the verified legacy OwnDesk prefix to its owner.")
        if self.action != "uninstall":
            report = Report("preflight")
            preflight(report, self.prefix, build=build_needed, runtime=self.runtime, clients=self.clients, link=self.link)
            if dry_run or report.failed:
                report.emit()
            if report.failed:
                raise Unsafe("Preflight failed. Resolve the reported checks before installing.")
        if dry_run or self.action == "verify":
            with locked(self.prefix, shared=True) if self.prefix.exists() else nullcontext():
                current, _ = self.inspect()
                if dry_run:
                    print("Current", current.name if current else "none")
                    print("Target", self.target.name if self.target else "none")
                if self.action != "verify":
                    self.idle()
                if self.action == "install" and current and current != self.target:
                    verify_code(current)
                if self.target and not build_needed:
                    self.verified = verify_code(self.target, self.commit)
                if self.action == "verify":
                    self.verify_selection()
                    print("Verified", self.target.name)
            return
        if self.action == "install":
            self.prefix.mkdir(parents=True, exist_ok=True, mode=0o700)
        with locked(self.prefix, wait=10) as prefix_info:
            with allocation(self.runtime):
                initial = self.inspect()
                self.idle()
            if prefix_info.st_mode & 0o022:
                check_prefix(self.prefix, upgrade=self.action == "install")
                verify_legacy(initial[0])
                fd = os.open(self.prefix, os.O_DIRECTORY | os.O_NOFOLLOW)
                try:
                    if not os.path.samestat(prefix_info, os.fstat(fd)):
                        raise Unsafe("Installation changed during migration.")
                    os.fchmod(fd, 0o700)
                finally:
                    os.close(fd)
                check_prefix(self.prefix)
                print("Restricted the verified legacy OwnDesk prefix to its owner.", file=sys.stderr)
            if self.action == "install" and initial[0] and initial[0] != self.target:
                verify_code(initial[0])
            if self.target:
                if self.commit and not os.path.lexists(self.target):
                    if not build_needed:
                        raise Unsafe("The prepared release disappeared. Retry to check build prerequisites.")
                    build(self.target, self.commit)
                self.verified = verify_code(self.target, self.commit)
            with allocation(self.runtime):
                if self.inspect() != initial or (self.target and identity(self.target) != self.verified):
                    raise Unsafe("Installation changed during preparation. Retry.")
                self.idle()
                self.switch(*initial)
            if self.action == "uninstall":
                collect(self.prefix, self.runtime, apply=True, days=0, uninstall=True)
            else:
                print(self.target)
                if self.clients:
                    print_register(self.prefix / "current", self.clients)


def main():
    parser = argparse.ArgumentParser(prog="./install.sh", description=__doc__, allow_abbrev=False)
    parser.add_argument("--prefix", type=Path, default=DEFAULT_PREFIX)
    parser.add_argument("--no-link", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="preflight and plan without writing")
    parser.add_argument("--client", action="append", choices=("none", *CLIENTS), default=[],
                        help="preflight and print registration for this client. Repeat to select several")
    action = parser.add_mutually_exclusive_group()
    for name, help_text in (
        ("print-register", "print registration commands only (all clients unless selected)"),
        ("verify", "check current release integrity, CLI, MCP discovery and linked units"),
        ("rollback", "verify and switch to the previous release, keeping the current one for recovery"),
        ("uninstall", "unlink managed units and collect eligible releases, keeping user data"),
    ):
        action.add_argument("--" + name, dest="action", action="store_const", const=name, help=help_text)
    parser.set_defaults(action="install")
    args = parser.parse_args()
    explicit = bool(args.client)
    if "none" in args.client and len(args.client) > 1:
        parser.error("choose none or named clients")
    args.client = sorted(set(args.client) - {"none"})
    if args.action == "print-register":
        print_register(check_prefix(args.prefix) / "current", args.client if explicit else CLIENTS)
        return
    Installation(args).execute(args.dry_run)


if __name__ == "__main__":
    try:
        main()
    except Unsafe as failure:
        sys.exit(str(failure))
    except (OSError, RuntimeError, subprocess.SubprocessError):
        sys.exit("Installation failed. Check the Git checkout, prefix, runtime, disk and concurrent installers.")

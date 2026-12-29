"""Explicit client launch and shell attachment. Never source a project's files."""
from hashlib import sha256
import os
import sys
from types import SimpleNamespace

SCRIPT = os.path.realpath(__file__)
ROOT = os.path.dirname(os.path.dirname(SCRIPT))
RUNTIME = f"/run/user/{os.getuid()}"
IDS = {"t3": "T3CODE_THREAD_ID", "codex": "CODEX_THREAD_ID", "claude": "CLAUDE_CODE_SESSION_ID"}
PRIVATE = """
    DISPLAY XAUTHORITY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS DBUS_SESSION_BUS_PID
    DBUS_STARTER_ADDRESS DBUS_STARTER_BUS_TYPE SESSION_MANAGER AT_SPI_BUS_ADDRESS
    AGENT_DESKTOP_TOKEN AGENT_DESKTOP_ID AGENT_DESKTOP_LEASE_ID AGENT_DESKTOP_EXPECTED_LEASE
    AGENT_DESKTOP_EXPECTED_DISPLAY AGENT_DESKTOP_EXPECTED_BUS OWNDESK_DOWNLOADS OWNDESK_PROJECT_DIR
    BASH_ENV ENV
""".split()


def identity(args, env):
    if args.new:
        import uuid
        return str(uuid.uuid4())
    if args.agent:
        value = env.get(IDS[args.agent])
    elif args.id is not None:
        value = args.id
    else:
        values = {env[k] for k in ("AGENT_DESKTOP_ID", "T3CODE_THREAD_ID") if k in env}
        if not values:
            values = {env[k] for k in IDS.values() if k in env}
        if len(values) != 1:
            sys.exit("Select one session with --agent or --id. Use scope --new for a new client.")
        value, = values
    if (not value or not value.strip() or any(ord(c) < 32 or ord(c) == 127 or c == "$" for c in value)
            or value in ("%T3CODE_THREAD_ID%", "owndesk-login")):
        sys.exit("A resolved, non-login session ID is required.")
    return value


def delegated():
    try:
        with open("/proc/self/cgroup") as f:
            cgroups = f.read()
    except (OSError, UnicodeError):
        return False
    return any(line.startswith("0::") and f"/user@{os.getuid()}.service/" in line
               for line in cgroups.splitlines())


def desktop_bin(path):
    prefix = f"{RUNTIME}/agent-desktop-"
    if not path.startswith(prefix):
        return False
    import re
    return re.fullmatch(r"[a-f0-9]{12}/bin/?", path[len(prefix):]) is not None


def clean(env):
    # In particular, a nested client must not run the outer session's Chrome or sudo wrapper.
    if "AGENT_DESKTOP_TOKEN" in env:
        for key in ("XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME",
                    "XDG_CONFIG_DIRS", "XDG_DATA_DIRS", "DCONF_PROFILE", "GSETTINGS_BACKEND",
                    "BROWSER", "TMPDIR", "XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP",
                    "XDG_SESSION_TYPE", "DESKTOP_SESSION", "XDG_MENU_PREFIX"):
            env.pop(key, None)
    for key in PRIVATE:
        env.pop(key, None)
    env["PATH"] = ":".join(p for p in env.get("PATH", os.defpath).split(":")
                           if p and not desktop_bin(p))
    env["XDG_RUNTIME_DIR"] = RUNTIME
    env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={RUNTIME}/bus"


def start_mcp(env):
    sys.path.insert(0, os.path.join(ROOT, "mcp"))
    from server import serve

    env["OWNDESK_PROJECT_DIR"] = env["PWD"]
    serve(env, os.path.join(ROOT, "mcp/.venv/bin/python"))


def parse(mode, argv):
    args = SimpleNamespace(agent=None, id=None, new=False, cwd=None, command=[])
    if mode == "mcp" and not argv:
        return args  # Registered clients supply the session via the environment.
    import argparse

    parser = argparse.ArgumentParser(prog=f"agent-desktop {mode}", allow_abbrev=False)
    parser.add_argument("--cwd", help="project directory (default: current working directory)")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--agent", choices=IDS)
    choice.add_argument("--id")
    if mode != "shell":
        choice.add_argument("--new", action="store_true", help="allocate a fresh session identity")
    if mode != "mcp":
        parser.add_argument("command", nargs=argparse.REMAINDER, help="-- COMMAND [ARGS...]")
    parser.parse_args(argv, namespace=args)
    if args.command[:1] == ["--"]:
        args.command = args.command[1:]
    if mode != "mcp" and not args.command:
        parser.error("supply an existing session and -- COMMAND [ARG ...]")
    return args


def main(mode, argv):
    if mode in ("_inside", "_inside-mcp"):
        if not delegated():
            sys.exit("The user service did not enter its delegated cgroup.")
        env = dict(os.environ)
        clean(env)
        env["PWD"] = os.getcwd()
        if mode == "_inside-mcp":
            return start_mcp(env)
        os.execvpe(argv[0], argv, env)

    args = parse(mode, argv)
    command = args.command
    env = dict(os.environ)
    key = identity(args, env)
    inherited = env.get("AGENT_DESKTOP_TOKEN")
    expected = env.get("AGENT_DESKTOP_LEASE_ID")
    display = env.get("DISPLAY")
    bus = env.get("DBUS_SESSION_BUS_ADDRESS")
    clean(env)
    if args.new:
        for name in ("CODEX_THREAD_ID", "CLAUDE_CODE_SESSION_ID"):
            env.pop(name, None)
    if args.cwd:
        os.chdir(args.cwd)
    env.update(T3CODE_THREAD_ID=key, PWD=os.getcwd())
    if mode == "shell":
        token = sha256(os.fsencode(key)).hexdigest()[:12]
        if inherited == token:
            if not expected or not display or not bus:
                sys.exit("Missing inherited desktop lease or display. Attach from a clean shell.")
            env.update(AGENT_DESKTOP_EXPECTED_LEASE=expected, AGENT_DESKTOP_EXPECTED_DISPLAY=display,
                       AGENT_DESKTOP_EXPECTED_BUS=bus)
        elif inherited is not None and not (args.id or args.agent):
            sys.exit("Inherited a different desktop. Select the inner session explicitly.")
        env["AGENT_DESKTOP_ID"] = key
        cli = os.path.join(ROOT, "bin/agent-desktop")
        os.execve(cli, [cli, "_shell", *command], env)
    if not delegated():
        # A scope may be unable to move an sshd child across the delegation boundary.
        # Start a service *inside* the manager. Preserve stdio, literal argv and cwd.
        # Only forward the selected ID and PATH, never import the SSH environment.
        command = ["systemd-run", "--user", "--quiet", "--wait", "--collect", "--no-ask-password",
                   "--service-type=exec", "--pty" if os.isatty(0) and os.isatty(1) else "--pipe",
                   "--same-dir", "--expand-environment=no", "--description=OwnDesk client",
                   "--setenv=T3CODE_THREAD_ID", "--setenv=PATH", "--", "/usr/bin/python3",
                   "-IBS", SCRIPT, "_inside-mcp" if mode == "mcp" else "_inside",
                   *command]
    elif mode == "mcp":
        return start_mcp(env)
    os.execvpe(command[0], command, env)


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2:])
    except OSError:
        sys.exit("Cannot launch. Check the project directory, executable and systemd user session.")

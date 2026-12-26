"""Bounded connectivity checks. No implicit public probe endpoints or repair commands."""
import argparse
import ipaddress
import json
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host import Report, run


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally echoes invalid arguments, including user@host and typos.
        self.exit(2, f"Invalid arguments. See {self.prog} --help.\n")


def host_name(value):
    if len(value) <= 253 and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", value):
        return value
    if "%" not in value:
        try:
            ipaddress.IPv6Address(value)
            return value
        except ValueError:
            pass
    raise argparse.ArgumentTypeError("expected a host name or IP address")


def destination(value):
    user, sep, host = value.rpartition("@")
    if sep and not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}", user):
        raise argparse.ArgumentTypeError("invalid SSH user")
    host_name(host)
    return value


def options(parser):
    parser.add_argument("--ssh", type=destination, metavar="[USER@]HOST")
    parser.add_argument("--attempts", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--timeout", type=int, choices=range(1, 16), default=6, metavar="SECONDS",
                        help="deadline per probe attempt, 1 to 15 seconds")


def retry(attempts, probe):
    for n in range(attempts):
        if n:
            time.sleep(0.25 * 2**(n - 1))
        result, transient = probe()
        if not transient:
            break
    return result


SSH_FIX = {
    "unavailable": "Install an OpenSSH client.",
    "timeout": "Check reachability, firewall, SSH port and the remote user manager.",
    "offline": "Check link, route and VPN state. Retry when the target is reachable.",
    "dns": "Check the SSH alias, resolver and any required split DNS.",
    "host_key": "Independently verify the host fingerprint and known_hosts entry.",
    "auth": "Verify the SSH account, authorized keys and noninteractive agent access.",
    "refused": "Check the configured SSH port and sshd listener.",
    "transport": "Check the existing SSH configuration and server policy.",
    "remote": "Check the remote OwnDesk installation and user manager.",
    "invalid": "Require a matching monitor schema and no shell startup output.",
}


def ssh_failure(result):
    if result.code == 0:
        return None
    if result.code in (124, 125):
        return "timeout" if result.code == 124 else "invalid"
    if result.code == 127 and not result.err:
        return "unavailable"
    if result.code != 255:
        return "remote"
    message = result.err.lower()
    for kind, patterns in (
            ("host_key", ("host key verification failed", "host identification has changed", "host key is known")),
            ("auth", ("permission denied", "authentication failed", "too many authentication failures")),
            ("dns", ("resolve hostname", "name resolution", "name or service not known")),
            ("offline", ("unreachable", "no route to host", "network is down")),
            ("refused", ("connection refused",)), ("timeout", ("timed out", "timeout"))):
        if any(pattern in message for pattern in patterns):
            return kind
    return "transport"


def ssh(args, command):
    argv = ["ssh", "-nT", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oUpdateHostKeys=no",
            "-oCheckHostIP=no", "-oForwardAgent=no", "-oForwardX11=no", "-oClearAllForwardings=yes",
            "-oPermitLocalCommand=no", "-oAddKeysToAgent=no", "-oControlMaster=no", "-oControlPath=none",
            "-oRemoteCommand=none", "-oConnectionAttempts=1", f"-oConnectTimeout={args.timeout}",
            "--", args.ssh, command]

    def attempt():
        result = run(argv, timeout=args.timeout)
        return result, ssh_failure(result) in ("timeout", "dns", "offline", "refused", "transport")

    return retry(args.attempts, attempt)


def tailscale(timeout):
    result = run(["tailscale", "status", "--json", "--peers=false"], timeout=timeout)
    if result.code == 127:
        return "unavailable"
    if result.code == 124:
        return "timeout"
    try:
        data = json.loads(result.out)
        state = data.get("BackendState")
        if state in ("Stopped", "NeedsLogin", "NeedsMachineAuth", "Starting", "InUseOtherUser", "NoState"):
            return state
        if state == "Running" and result.code == 0:
            online = (data.get("Self") or {}).get("Online")
            if type(online) is bool:
                return "running" if online else "offline"
    except (ValueError, AttributeError, RecursionError):
        pass
    return "unknown"


TAIL_FIX = {
    "unavailable": "Install the optional tailscale CLI if this host uses it.",
    "Stopped": "Tailscale is stopped. Confirm operator intent.",
    "NeedsLogin": "Arrange a private Tailscale login with the operator.",
    "NeedsMachineAuth": "Ask the tailnet administrator to approve this device.",
    "InUseOtherUser": "Check which local account controls Tailscale with the administrator.",
    "NoState": "Wait for the local daemon to load its state and check tailscaled if it persists.",
    "Starting": "Wait for Tailscale startup and check the network route.",
    "offline": "Check connectivity to the Tailscale control plane.",
    "timeout": "Check local tailscaled responsiveness.",
    "unknown": "Check local tailscaled status and permissions.",
}


def default_route(timeout):
    """Report a candidate route. A route alone does not prove internet access."""
    for family in ([], ["-6"]):
        result = run(["ip", *family, "route", "show", "default"], timeout=timeout)
        if result.code == 127:
            return "unavailable", False
        if result.code:
            return ("timeout" if result.code == 124 else "unknown"), True
        for line in result.out.splitlines():
            fields = line.split()
            if fields[:1] == ["default"] and not {"linkdown", "dead", "unresolved"}.intersection(fields):
                return "present", False
    return "offline", True


ROUTE_FIX = {
    "unavailable": "Install iproute2 to inspect routing.",
    "timeout": "Routing query timed out. Check host load and iproute2.",
    "unknown": "Cannot query routes. Check iproute2 and network namespace access.",
    "offline": "No usable default route reported. Check the link, gateway and offline state.",
}


def check(args):
    report = Report("network")
    route = retry(args.attempts, lambda: default_route(args.timeout))
    report.check("network.route", route == "present", ROUTE_FIX.get(route), detail=route,
                 optional=bool(args.ssh or args.dns or args.tailscale))
    if args.dns:
        def resolve():
            answer = run(["getent", "ahosts", args.dns], timeout=args.timeout)
            return answer, (answer.code != 127 and (answer.code != 0 or not answer.out))

        result = retry(args.attempts, resolve)
        report.check("network.dns", not result.code and bool(result.out),
                     "Install getent (libc-bin on Ubuntu)." if result.code == 127 else
                     "Check the name, DNS resolver, search domains and VPN state.",
                     detail={124: "timeout", 127: "unavailable"}.get(result.code, ""))
    if args.tailscale:
        def vpn():
            state = tailscale(args.timeout)
            return state, state in ("Starting", "NoState", "offline", "timeout", "unknown")

        state = retry(args.attempts, vpn)
        report.check("network.tailscale", state == "running", TAIL_FIX.get(state), detail=state)
    if args.ssh:
        error = ssh_failure(ssh(args, "true"))
        report.check("network.ssh", error is None, SSH_FIX.get(error), detail=error)
    return report


if __name__ == "__main__":
    parser = Parser(prog="agent-desktop network", description=__doc__, allow_abbrev=False)
    options(parser)
    parser.add_argument("--dns", type=host_name, metavar="NAME", help="test host resolution via NSS")
    parser.add_argument("--tailscale", action="store_true", help="query the local daemon")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    sys.exit(check(args).emit(args.json))

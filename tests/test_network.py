"""Failure classification, deterministic retry bounds and privacy at the SSH boundary."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import network
from host import Result

PRIVATE = "never-echo-me"


def settings(**kwargs):
    return argparse.Namespace(**dict(dict(timeout=3, attempts=4, dns=None, ssh=None, tailscale=False), **kwargs))


class Network(unittest.TestCase):
    def test_literal_targets(self):
        for name in ("ops@box-1", "alias", "2001:db8::2", "192.0.2.2"):
            self.assertEqual(network.destination(name), name)
        for name in ("", "-oProxyCommand=x", "me@-host", "a\nb", "a\tb", "x;true", "x/y", "@box", "u@x@y"):
            with self.assertRaises(argparse.ArgumentTypeError):
                network.destination(name)

    def test_no_implicit_external_request(self):
        with patch.object(network, "run", return_value=Result(0)) as run, \
                patch.object(network.time, "sleep") as delay:
            self.assertTrue(network.check(settings()).failed)
        self.assertEqual([c.args[0] for c in run.call_args_list],
                         [["ip", "route", "show", "default"], ["ip", "-6", "route", "show", "default"]] * 4)
        self.assertEqual([c.args[0] for c in delay.call_args_list], [.25, .5, 1])

    def test_reject_unusable_routes_and_accept_ipv6(self):
        down = Result(0, "blackhole default\nunreachable default\ndefault dev test linkdown\n"
                         "default via gateway dev test dead\nprohibit default")
        with patch.object(network, "run", return_value=down):
            self.assertEqual(network.default_route(1), ("offline", True))
        with patch.object(network, "run", side_effect=[down, Result(0, "default via fe80::1 dev test")]):
            self.assertEqual(network.default_route(1), ("present", False))
        for code, state, again in ((127, "unavailable", False), (124, "timeout", True), (1, "unknown", True)):
            with patch.object(network, "run", return_value=Result(code, PRIVATE, PRIVATE)):
                self.assertEqual(network.default_route(1), (state, again))

    def test_ssh_errors_and_order(self):
        for error, kind, attempts in (
            ("Permission denied", "auth", 1), ("Host key verification failed", "host_key", 1),
            ("Connection timed out", "timeout", 4), ("Could not resolve hostname", "dns", 4),
            ("Network is unreachable", "offline", 4), ("Connection refused", "refused", 4),
        ):
            with patch.object(network, "run", return_value=Result(255, PRIVATE, error + PRIVATE)) as run, \
                    patch.object(network.time, "sleep"):
                result = network.ssh(settings(ssh="user@alias"), "true")
            self.assertEqual(network.ssh_failure(result), kind)
            self.assertEqual(run.call_count, attempts)
            argv = run.call_args.args[0]
            self.assertEqual(argv[-3:], ["--", "user@alias", "true"])
            self.assertIn("-oBatchMode=yes", argv)
            self.assertIn("-oStrictHostKeyChecking=yes", argv)
            self.assertIn("-oUpdateHostKeys=no", argv)
            self.assertIn("-oClearAllForwardings=yes", argv)
            self.assertEqual(run.call_args.kwargs["timeout"], 3)

    def test_transient_recovery_and_privacy(self):
        dns = iter((Result(124), Result(1), Result(0, PRIVATE)))
        tail = iter(("Starting", "NeedsMachineAuth"))
        commands = []

        def fake(argv, *, timeout):
            self.assertEqual(timeout, 3)
            commands.append(argv)
            if argv[0] == "ip":
                return Result(0, "default via gateway dev " + PRIVATE)
            if argv[0] == "getent":
                return next(dns)
            if argv == ["tailscale", "status", "--json", "--peers=false"]:
                return Result(0, json.dumps({"BackendState": next(tail), "AuthURL": PRIVATE, "Peer": PRIVATE}))
            if argv[0] == "ssh":
                return Result(255, PRIVATE, "Permission denied " + PRIVATE)
            raise AssertionError(argv)

        dst = settings(dns=PRIVATE, ssh=PRIVATE, tailscale=True)
        with patch.object(network, "run", side_effect=fake), patch.object(network.time, "sleep"), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(network.check(dst).emit(as_json=True), 1)
        self.assertNotIn(PRIVATE, out.getvalue())
        rows = {c["id"]: c for c in json.loads(out.getvalue())["checks"]}
        self.assertEqual(rows["network.ssh"]["detail"], "auth")
        self.assertEqual(rows["network.dns"]["status"], "ok")
        self.assertEqual(rows["network.tailscale"]["detail"], "NeedsMachineAuth")
        self.assertEqual([c[0] for c in commands], ["ip", "getent", "getent", "getent", "tailscale",
                                                    "tailscale", "ssh"])

    def test_cli_deadline_kills_wedged_ssh_and_bounds_retries(self):
        cli = Path(__file__).resolve().parents[1] / "bin/agent-desktop"
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, code in (("ip", "echo 'default dev test'"), ("ssh", """
echo attempt >> "$HOME/calls"
echo "$PRIVATE" >&2
sleep 30 &
wait
""")):
                script = folder / name
                script.write_text("#!/bin/sh\n" + code)
                script.chmod(0o700)
            env = dict(HOME=tmp, PATH=tmp + ":/usr/bin:/bin", PRIVATE=PRIVATE)
            start = time.monotonic()
            result = subprocess.run([cli, "network", "--ssh", PRIVATE, "--attempts", "2", "--timeout", "1",
                                     "--json"], env=env, capture_output=True, text=True, timeout=8)
            self.assertLess(time.monotonic() - start, 7)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout)["checks"][-1]["detail"], "timeout")
            self.assertEqual((folder / "calls").read_text().splitlines(), ["attempt"] * 2)
            self.assertNotIn(PRIVATE, result.stdout + result.stderr)
            self.assertFalse((folder / ".ssh").exists())

    def test_tailscale_whitelist(self):
        for body, expected in (("bad json", "unknown"), ('{"BackendState":"NeedsLogin"}', "NeedsLogin"),
                               ('{"BackendState":"Stopped"}', "Stopped"),
                               ('{"BackendState":"InUseOtherUser"}', "InUseOtherUser"),
                               ('{"BackendState":"NoState"}', "NoState"),
                               ('{"BackendState":"Running"}', "unknown"),
                               ('{"BackendState":"Running","Self":{"Online":"secret"}}', "unknown"),
                               ('{"BackendState":"Running","Self":{"Online":false}}', "offline"),
                               ('{"BackendState":"Running","Self":{"Online":true}}', "running"),
                               ('{"BackendState":"arbitrary-secret"}', "unknown")):
            with patch.object(network, "run", return_value=Result(0, body)):
                self.assertEqual(network.tailscale(2), expected)


if __name__ == "__main__":
    unittest.main()

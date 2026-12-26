"""No real desktop, secrets or host changes in read-only checks."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import host

CANARY = "synthetic-token-DO-NOT-PRINT"


def snapshot(home):
    return {str(p.relative_to(home)): (p.lstat().st_mode, p.lstat().st_mtime_ns, p.lstat().st_size)
            for p in home.rglob("*")}


class Host(unittest.TestCase):
    def test_doctor_privacy_and_stable_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / CANARY
            home.mkdir()
            ctl = home / "systemctl"
            ctl.write_text("""#!/bin/bash
case "$2" in
    show|is-active|is-enabled) echo "$SECRET"; echo "$SECRET" >&2; exit 1 ;;
    *) touch "$HOME/unexpected" ;;
esac
""")
            ctl.chmod(0o700)
            config = home / ".config/agent-desktop/config"
            config.parent.mkdir(parents=True)
            config.write_text('MAX_DESKTOPS=$(touch "$HOME/executed") # ' + CANARY)
            state = home / ".local/state/agent-desktop/0123456789ab"
            state.mkdir(parents=True)
            (state / "thread-id").write_text(CANARY)
            (state / "lease").touch()
            env = dict(HOME=str(home), PATH=f"{home}:/usr/bin:/bin", SECRET=CANARY,
                       T3CODE_THREAD_ID=CANARY, XDG_CONFIG_HOME=str(home / ".config"))
            before = snapshot(home)
            previous = None
            for flag in (["--json"], ["--report"], []):
                result = subprocess.run([ROOT / "bin/agent-desktop", "doctor", *flag], env=env,
                                        capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 1)
                self.assertNotIn(CANARY, result.stdout + result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(before, snapshot(home))
                if not flag:
                    continue
                document = json.loads(result.stdout)
                self.assertFalse(document["ok"])
                self.assertEqual(document["schema"], 1)
                checks = document["checks"]
                ids = [row["id"] for row in checks]
                self.assertEqual(len(ids), len(set(ids)))
                for key in ("release.current", "pool.capacity", "systemd.user", "systemd.reaper",
                            "disk.release", "disk.runtime", "mcp.supervisor", "mcp.python"):
                    self.assertIn(key, ids)
                if previous:
                    self.assertEqual(ids, previous)
                    self.assertTrue(document["redacted"])
                    self.assertTrue(all(set(row) <= {"id", "status", "fix"} for row in checks))
                previous = ids

    def test_private_manager_runtime(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as bus:
            directory = Path(tmp)
            self.assertFalse(host.manager_runtime(directory))
            bus.bind(str(directory / "bus"))
            self.assertTrue(host.manager_runtime(directory))
            directory.chmod(0o770)
            self.assertFalse(host.manager_runtime(directory))
            directory.chmod(0o700)
            (directory / "alias").symlink_to(directory)
            self.assertFalse(host.manager_runtime(directory / "alias"))
            (directory / "bus").rename(directory / "other")
            (directory / "bus").symlink_to("other")
            self.assertFalse(host.manager_runtime(directory))

    def test_stale_ssh_config_does_not_increase_capacity(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            config = home / ".config/agent-desktop/config"
            config.parent.mkdir(parents=True)
            config.write_text("MAX_DESKTOPS=1\n")
            other = home / "ssh-config"
            other.mkdir()
            with patch.dict(os.environ, dict(HOME=tmp, XDG_CONFIG_HOME=str(other), PATH="/usr/bin:/bin"),
                            clear=True):
                self.assertEqual(host.capacity(), (1, True))
                custom = other / "agent-desktop/config"
                custom.parent.mkdir()
                custom.write_text("MAX_DESKTOPS=3\n")
                self.assertEqual(host.capacity(), (3, True))
                unit = home / ".config/systemd/user/agent-desktop@.service"
                unit.parent.mkdir(parents=True)
                unit.symlink_to(ROOT / "systemd" / unit.name)
                self.assertEqual(host.config_home(), home / ".config")
                self.assertEqual(host.capacity(), (3, True))
                os.environ["AGENT_DESKTOP_TOKEN"] = "private"
                self.assertEqual(host.capacity(), (1, True))
                os.environ["AGENT_DESKTOP_CONFIG"] = str(custom)
                self.assertEqual(host.capacity(), (3, True))

    def test_space_thresholds(self):
        self.assertEqual(host.disk_status(None), "fail")
        self.assertEqual(host.disk_status(dict(free_mib=150, free_inodes=None)), "warn")
        self.assertEqual(host.disk_status(dict(free_mib=4000, free_inodes=12)), "fail")
        self.assertEqual(host.disk_status(dict(free_mib=700, free_inodes=9000), True), "fail")
        self.assertEqual(host.disk_status(dict(free_mib=2048, free_inodes=10000), True), "ok")
        with patch.object(os, "statvfs", side_effect=PermissionError):
            self.assertIsNone(host.space(ROOT))

    def test_deadlines_and_limits(self):
        start = time.monotonic()
        # A subprocess keeps the output pipe open after the parent has exited.
        result = host.run(["sh", "-c", "sleep 10 & exit 0"], timeout=0.15)
        self.assertEqual(result, host.Result(124))
        self.assertLess(time.monotonic() - start, 2)
        self.assertEqual(host.run(["head", "-c", "4096", "/dev/zero"], limit=1024), host.Result(125))
        self.assertEqual(host.run(["/nonexistent"]), host.Result(127))
        self.assertEqual(host.run(["sh", "-c", "echo ok; echo error >&2"]), host.Result(0, "ok", "error"))


if __name__ == "__main__":
    unittest.main()

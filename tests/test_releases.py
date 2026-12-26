import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import collect
import doctor
import releases
from host import UNITS


def fixture_release(prefix, name):
    prefix.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = prefix / name
    for rel in ("bin", "lib", "mcp/.venv/bin", "systemd"):
        (path / rel).mkdir(parents=True)
    for rel in ("bin/agent-desktop", "lib/session", "mcp/owndesk-mcp"):
        (path / rel).write_text("#!/bin/bash\necho ready; read -r line || :\n")
        (path / rel).chmod(0o700)
    shutil.copy(ROOT / "mcp/server.py", path / "mcp/server.py")
    (path / "mcp/.venv/.runtime-ready").touch()
    (path / "mcp/.venv/bin/python").symlink_to(sys.executable)
    for unit in UNITS:
        (path / "systemd" / unit).write_text("unit\n")
    releases.seal(path, name.ljust(40, "0"))
    os.utime(path / ".complete", (1, 1))
    return path


class Releases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = self.runtime = Path(tmp.name)
        self.prefix = self.home / "releases"
        env = patch.dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / ".config"))
        env.start()
        self.addCleanup(env.stop)
        self.active = self.release(1)
        self.previous = self.release(2)
        self.old = self.release(3)
        (self.prefix / "current").symlink_to(self.active.name)
        (self.prefix / "rollback").symlink_to(self.previous.name)

    def release(self, number):
        return fixture_release(self.prefix, f"{number:07x}")

    def sweep(self, apply=True):
        with releases.locked(self.prefix, shared=not apply):
            rows = collect.collect(self.prefix, self.runtime, apply=apply)
        return {row["release"]: row["reason"] for row in rows}

    def test_doctor_distinguishes_legacy_layout_from_a_corrupt_manifest(self):
        marker = self.active / ".complete"
        with patch.object(doctor, "run") as probe, patch.object(doctor, "preflight"):
            for content, status in [("", "warn"), ("{", "fail")]:
                marker.write_text(content)
                report = doctor.diagnose(self.prefix, [])
                checks = {item["id"]: item for item in report.checks}
                self.assertEqual(checks["release.current"]["status"], status)
                self.assertIn("Skipped", checks["mcp.python"]["fix"])
                probe.assert_not_called()
            marker.write_text("")
            (self.active / "lib/releases.py").touch()
            report = doctor.diagnose(self.prefix, [])
            self.assertEqual(next(r for r in report.checks if r["id"] == "release.current")["status"], "fail")
            probe.assert_not_called()

    def test_preview_and_narrow_apply(self):
        pinned = self.release(4)
        (pinned / ".pin").touch()
        legacy = self.release(5)
        (legacy / ".complete").write_text("")
        recent = self.release(6)
        (recent / ".complete").touch()
        unknown = self.release(7)
        (unknown / "user-document").write_text("keep")
        partial = self.release(8)
        (partial / "mcp/.venv/.runtime-ready").unlink()
        edited = self.release(9)
        (edited / "lib/session").write_text("modified")
        extra = self.release(10)
        (extra / "mcp/.venv/more").symlink_to(self.home)
        alias = self.prefix / "abcabc"
        alias.symlink_to(self.home)
        linked = self.release(11)
        (self.prefix / "chosen").symlink_to(linked.name)
        data = self.home / ".local/share/agent-desktop/login"
        data.mkdir(parents=True)
        (data / "keep").touch()
        self.assertEqual(self.sweep(False)[self.old.name], "would-remove")
        self.assertTrue(self.old.is_dir())
        self.assertFalse((self.runtime / "agent-desktops.lock").exists())
        rows = self.sweep()
        self.assertEqual(rows[self.old.name], "removed")
        self.assertFalse(self.old.exists())
        for path in (unknown, edited, extra, legacy, partial, alias, pinned, recent, linked,
                     self.active, self.previous):
            self.assertTrue(path.exists())
            self.assertNotEqual(rows[path.name], "removed")
        self.assertTrue((data / "keep").exists())
        self.assertEqual((unknown / "user-document").read_text(), "keep")
        self.assertNotIn("removed", self.sweep().values())

    def test_idle_client_pins_release_before_any_tool_call(self):
        with subprocess.Popen([sys.executable, "-IB", self.old / "mcp/server.py"],
                              env=dict(os.environ, T3CODE_THREAD_ID="synthetic"), text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as client:
            try:
                self.assertEqual(client.stdout.readline().strip(), "ready")
                self.assertFalse((self.home / ".local/state").exists())
                self.assertEqual(self.sweep()[self.old.name], "busy")
                self.assertTrue(self.old.is_dir())
            finally:
                client.stdin.close()
                client.wait(timeout=4)
        self.assertEqual(self.sweep()[self.old.name], "removed")

    def test_client_arriving_during_inventory_wins(self):
        original = collect.verify
        for apply in (False, True):
            with contextlib.ExitStack() as client:
                def connected(path):
                    client.enter_context(releases.locked(path, shared=True))
                    return original(path)
                with patch.object(collect, "verify", side_effect=connected):
                    self.assertEqual(self.sweep(apply)[self.old.name], "busy")
                self.assertTrue(self.old.is_dir())
        self.assertEqual(self.sweep()[self.old.name], "removed")

    def test_direct_supervisor_without_python_pin(self):
        binary = self.old / "mcp/owndesk-mcp"
        shutil.copy("/bin/sleep", binary)
        (self.old / ".complete").unlink()
        releases.seal(self.old, self.old.name.ljust(40, "0"))
        os.utime(self.old / ".complete", (1, 1))
        with subprocess.Popen([binary, "30"]) as process:
            try:
                self.assertEqual(self.sweep()[self.old.name], "active")
                self.assertTrue(binary.exists())
            finally:
                process.terminate()
        self.assertEqual(self.sweep()[self.old.name], "removed")

    def test_bad_selectors_and_links_fail_closed(self):
        for name in ("current", "rollback"):
            link = self.prefix / name
            target = link.readlink()
            for bad in ("../outside", "broken", "abcdef123"):
                link.unlink()
                link.symlink_to(bad)
                with self.assertRaises(releases.Unsafe):
                    self.sweep()
                self.assertTrue(self.old.is_dir())
            link.unlink()
            link.symlink_to(target)
        (self.runtime / "agent-desktops.lock").symlink_to(self.active / "lib/session")
        with self.assertRaises(OSError):
            self.sweep()
        self.assertTrue(self.old.is_dir())

    def test_pins_and_changes_during_detach(self):
        @contextlib.contextmanager
        def pin(_runtime):
            (self.old / ".pin").touch()
            yield
        with patch.object(collect, "allocation", pin):
            self.assertEqual(self.sweep()[self.old.name], "changed")
        (self.old / ".pin").unlink()
        original = collect.verify

        def changed(path):
            if path.parent != self.prefix:
                (path / "user-file").write_text("late")
            return original(path)
        with patch.object(collect, "verify", changed):
            self.assertEqual(self.sweep()[self.old.name], "changed")
        self.assertEqual((self.old / "user-file").read_text(), "late")

    def test_allocation_and_prefix_serialization(self):
        with releases.locked(self.prefix), self.assertRaises(BlockingIOError):
            self.sweep()
        finished = threading.Event()
        results = []

        def compete():
            results.append(self.sweep()[self.old.name])
            finished.set()

        with releases.allocation(self.runtime):
            t = threading.Thread(target=compete)
            t.start()
            self.assertFalse(finished.wait(.25))
            self.assertTrue(self.old.is_dir())
        t.join(timeout=3)
        self.assertEqual(results, ["removed"])

    def test_active_reference_and_mount_preserved(self):
        record = self.runtime / "agent-desktop-123456789abc"
        record.mkdir()
        (record / "config").symlink_to(self.old / "config")
        self.assertEqual(self.sweep()[self.old.name], "referenced")
        (record / "config").unlink()
        with patch.object(releases, "has_mount", return_value=True):
            self.assertEqual(self.sweep()[self.old.name], "unknown")

    def test_cli_preview_even_without_user_manager(self):
        output = subprocess.check_output([ROOT / "bin/agent-desktop", "gc", "--prefix", self.prefix,
                                          "--json"], text=True)
        parsed = json.loads(output)
        self.assertFalse(parsed["apply"])
        self.assertIn("would-remove", {row["reason"] for row in parsed["releases"]})
        cmd = [ROOT / "bin/agent-desktop", "gc", "--prefix", self.prefix, "--dry-run", "--json"]
        self.assertEqual(json.loads(subprocess.check_output(cmd))["releases"], parsed["releases"])
        self.assertEqual(subprocess.run([*cmd, "--apply"], capture_output=True).returncode, 2)
        self.assertTrue(self.old.is_dir())
        with releases.locked(self.prefix):
            result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(json.loads(result.stdout)["ok"])
        self.assertNotIn(str(self.prefix), result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()

"""The installer must never write client configuration or commandeer another install."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
from install import Installation, archive, git, replace_link, verify_legacy
from releases import Unsafe, check_prefix
from test_releases import fixture_release


class Setup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.prefix = self.home / "managed folder"
        env = patch.dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / ".config"),
                         XDG_RUNTIME_DIR=str(self.home))
        env.start()
        self.addCleanup(env.stop)

    def test_print_only_selected_client(self):
        for name in ("codex", "claude", "opencode", "none"):
            result = subprocess.run([ROOT / "install.sh", "--prefix", self.prefix, "--print-register",
                                     "--client", name], capture_output=True, text=True, check=True)
            output = result.stdout
            self.assertEqual(result.stderr, "")
            self.assertFalse(list(self.home.iterdir()))
            if name == "none":
                self.assertEqual(output, "")
            elif name == "opencode":
                config = json.loads(output.splitlines()[-1])
                self.assertEqual(config["mcp"]["pyautogui"]["command"],
                                 [str(self.prefix / "current/bin/agent-desktop"), "mcp"])
            else:
                self.assertIn(f"{name} mcp add", output)
                self.assertIn("agent-desktop' mcp", output)
                self.assertNotIn("opencode.jsonc", output)
                self.assertNotIn("claude mcp" if name == "codex" else "codex mcp", output)

    def test_exclusive_client_choices(self):
        for choices in (["--client", "none", "--client", "codex"], ["--client", "all"]):
            result = subprocess.run([ROOT / "install.sh", "--prefix", self.prefix, "--dry-run", *choices],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(list(self.home.iterdir()))

    def test_pre_manifest_python_and_rust_releases(self):
        for name in ("3850c0f", "78da6b0", git("rev-parse", "--short", "HEAD").decode().strip()):
            path = self.prefix / name
            path.mkdir(parents=True)
            subprocess.run(["tar", "-x", "-C", path], input=archive(name), check=True)
            for unit in (path / "systemd").glob("*.service"):
                unit.write_text(unit.read_text().replace("%h/.local/lib/owndesk/current", str(self.prefix / "current")))
            (path / "mcp/.venv/bin").mkdir(parents=True)
            (path / "mcp/.venv/bin/python").symlink_to(sys.executable)
            (path / "mcp/.venv/.runtime-ready").touch()
            (path / ".complete").touch()
            if (path / "mcp/Cargo.toml").exists():
                (path / "mcp/owndesk-mcp").touch(mode=0o700)
            if not (path / "lib/releases.py").exists():
                verify_legacy(path)
                (path / "mcp/server.py").write_text("changed")
            with self.assertRaises(Unsafe):
                verify_legacy(path)

    def test_registration_after_legacy_rollback(self):
        self.prefix.mkdir(mode=0o700)
        legacy = self.prefix / "78da6b0"
        self.prefix.mkdir(mode=0o700)
        legacy.mkdir()
        (legacy / ".complete").touch()
        (self.prefix / "current").symlink_to(legacy.name)
        result = subprocess.check_output([ROOT / "install.sh", "--prefix", self.prefix, "--print-register",
                                          "--client", "opencode"], text=True)
        command = json.loads(result.splitlines()[-1])["mcp"]["pyautogui"]["command"]
        self.assertEqual(command, [str(self.prefix / "current/mcp/.venv/bin/python"), "-u",
                                   str(self.prefix / "current/mcp/server.py")])
        self.assertIn("scope --new", result)

    def test_legacy_prefix_allowance_is_narrow(self):
        path = self.home / ".local/lib/owndesk"
        path.mkdir(parents=True)
        release = fixture_release(path, "78da6b0")
        (path / "current").symlink_to(release.name)
        path.chmod(0o770)
        with self.assertRaises(Unsafe):
            check_prefix(path, upgrade=True)
        (release / ".complete").write_text("")
        with self.assertRaises(Unsafe):
            check_prefix(path)
        self.assertEqual(check_prefix(path, upgrade=True), path)
        args = argparse.Namespace(prefix=path, no_link=True, action="install", client=[])
        with patch("install.RUNTIME", self.home):
            app = Installation(args)
        with patch("install.preflight"), patch.object(app, "idle"), self.assertRaises(Unsafe):
            app.execute(False)
        self.assertEqual(path.stat().st_mode & 0o777, 0o770)  # unknown contents left alone

    def test_allocator_lock_is_independent_of_ambient_runtime(self):
        args = argparse.Namespace(prefix=self.prefix, no_link=False, action="verify", client=[])
        self.assertEqual(Installation(args).runtime, Path("/run/user") / str(os.getuid()))

    def test_protect_other_installations_and_data(self):
        for path in (self.home, self.home / ".local/share/agent-desktop/data",
                     self.home / "Downloads", self.home / ".config/systemd/user"):
            with self.assertRaises(Unsafe):
                check_prefix(path)
        self.prefix.symlink_to(self.home)
        with self.assertRaises(Unsafe):
            check_prefix(self.prefix)
        self.prefix.unlink()
        release = fixture_release(self.prefix, "abcd001")
        self.prefix.chmod(0o770)
        with self.assertRaises(Unsafe):
            check_prefix(self.prefix)
        self.prefix.chmod(0o700)
        (self.prefix / "current").symlink_to(release.name)
        args = argparse.Namespace(prefix=self.prefix, no_link=False, action="verify", client=[])
        app = Installation(args)
        app.units.mkdir(parents=True)
        for path in app.paths:
            path.parent.mkdir(exist_ok=True)
            path.write_text("private")
            with self.assertRaises(Unsafe):
                app.inspect()
            self.assertEqual(path.read_text(), "private")
            for target in (None, self.prefix / "current"):
                with self.assertRaises(Unsafe):
                    replace_link(path, target)
                self.assertEqual(path.read_text(), "private")
            path.unlink()


if __name__ == "__main__":
    unittest.main()

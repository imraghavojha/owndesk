"""Model only the unit boundary. Use real directories, leases and kernel locks."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import smoke
from host import Report, Result


class Smoke(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        with patch.dict(os.environ, SECRET="private", SSH_AUTH_SOCK="/socket", XAUTHORITY="/private"):
            self.session = smoke.Synthetic(home, home)
        self.login = home / ".local/share/agent-desktop/keep/chrome/Default/Cookies"
        self.login.parent.mkdir(parents=True)
        self.login.write_text("synthetic-only")
        fake = patch.object(smoke, "ctl", return_value=Result(0, "Job=\nActiveState=inactive"))
        fake.start()
        self.addCleanup(fake.stop)
        self.report = Report("smoke")

    def test_synthetic_directory_and_cleanup(self):
        session = self.session
        calls = []

        def fake(argv, env, timeout):
            self.assertEqual(env["T3CODE_THREAD_ID"], session.key)
            self.assertEqual(env["AGENT_DESKTOP_ID"], session.key)
            for key in ("DISPLAY", "SECRET", "SSH_AUTH_SOCK", "XAUTHORITY"):
                self.assertNotIn(key, env)
            self.assertGreater(timeout, 0)
            self.assertEqual(list((session.data / "chrome").iterdir()), [])
            calls.append(argv[1])
            return Result(1 if "smoke" in argv else 0, "secret", "secret")

        with patch.object(smoke, "run", side_effect=fake):
            session.run("cli", self.report)
        self.assertEqual(calls, ["start", "-IBS", "stop"])
        self.assertTrue(self.report.failed)
        self.assertEqual(self.report.checks[-1]["status"], "ok")
        self.assertNotIn("secret", json.dumps(self.report.checks))
        self.assertEqual(self.login.read_text(), "synthetic-only")
        self.assertFalse(any(path.exists() for path in session.created))

    def test_reservation_does_not_adopt_existing_profile(self):
        session = self.session
        session.data.symlink_to(self.login.parent)
        with patch.object(smoke, "run") as run:
            session.run("cli", self.report)
        run.assert_not_called()
        self.assertTrue(self.report.failed)
        self.assertTrue(session.data.is_symlink())
        self.assertTrue(self.login.exists())

    def test_stop_failure_preserves_synthetic_tree(self):
        with patch.object(smoke, "run", return_value=Result(1)) as run:
            self.session.run("cli", self.report)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(self.report.checks[-1]["status"], "fail")
        self.assertTrue(self.session.data.is_dir())

    def test_replaced_or_live_tree_is_never_deleted(self):
        self.session.reserve()
        self.session.data.rename(self.session.data.with_name("detached"))
        self.session.data.mkdir(mode=0o700)
        self.assertFalse(self.session.cleanup("cli", False))
        self.assertTrue(self.session.data.is_dir())


if __name__ == "__main__":
    unittest.main()

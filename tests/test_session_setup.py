"""Session defaults must preserve user edits and keep executable paths private."""
from pathlib import Path
from runpy import run_path
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
setup = run_path(str(ROOT / "lib/session-setup.py"))


class SessionDefaults(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def test_entries(self):
        vendor = self.root / "vendor"
        data = self.root / "data"
        personal = data / "applications"
        runtime = self.root / "runtime"
        vendor.mkdir()
        personal.mkdir(parents=True)
        runtime.mkdir()
        before = b"Exec=/usr/bin/chrome %U\nTryExec=/usr/bin/chrome\n[Desktop Action New]\nExec=chrome --new %u\n"
        wrapper = runtime / "bin/google-chrome"
        after = before.replace(b"/usr/bin/chrome", bytes(wrapper)).replace(b"Exec=chrome ", b"Exec=" + bytes(wrapper) + b" ")
        names = ["google-chrome.desktop", "com.google.Chrome.desktop", "chromium.desktop"]
        for name in names:
            (vendor / name).write_bytes(before)
        (personal / names[0]).write_bytes(after)
        edited = personal / names[1]
        edited.write_bytes(b"Name=Personal\n" + after)
        edited.chmod(0o740)
        (personal / names[2]).symlink_to(edited)

        setup["launchers"](runtime, data, vendor)
        for name in names:
            self.assertEqual((runtime / "share/applications" / name).read_bytes(), after)
        self.assertTrue(wrapper.samefile(ROOT / "lib/chrome-launch"))
        self.assertFalse((personal / names[0]).exists())
        self.assertEqual(edited.read_bytes(), b"Name=Personal\n" + after.replace(bytes(wrapper), b"google-chrome"))
        self.assertEqual(edited.stat().st_mode & 0o777, 0o740)
        self.assertTrue((personal / names[2]).is_symlink())

    def test_unreadable_entry(self):
        entry = self.root / "personal.desktop"
        entry.write_bytes(b"Exec=custom")
        with patch.object(Path, "read_bytes", side_effect=PermissionError):
            setup["migrate"](entry, b"vendor", b"/private/google-chrome")
        self.assertEqual(entry.read_bytes(), b"Exec=custom")

    def test_existing_office_preferences(self):
        setup["office_defaults"](self.root)
        prefs = self.root / "libreoffice/4/user/registrymodifications.xcu"
        self.assertEqual(prefs.read_bytes(), (ROOT / "config/libreoffice-preferences.xcu").read_bytes())
        prefs.write_bytes(b"custom")
        setup["office_defaults"](self.root)
        self.assertEqual(prefs.read_bytes(), b"custom")

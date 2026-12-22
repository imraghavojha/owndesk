"""Seed preferences before Chrome starts on a private desktop."""

import json
from pathlib import Path
import sys


def seed_preferences(path, downloads):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        prefs = json.loads(path.read_text())
    except FileNotFoundError:
        prefs = {}

    changed = False
    for section, *names in (
        (prefs.setdefault("signin", {}), "allowed", "allowed_on_next_startup"),
        (prefs.setdefault("sync", {}), "requested"),
        (prefs, "credentials_enable_service"),
        (prefs.setdefault("autofill", {}), "profile_enabled", "credit_card_enabled"),
    ):
        for name in names:
            if section.get(name) is not False:
                section[name] = False
                changed = True
    # Give each desktop its own folder, including a profile copied from the
    # login desktop. Leave a folder that someone chose in Chrome alone.
    download = prefs.setdefault("download", {})
    current = download.get("default_directory")
    if current != str(downloads) and (not current or Path(current).parent == downloads.parent):
        download["default_directory"] = str(downloads)
        changed = True
    # Chromium stops offering the session-restore infobar after three shows.
    browser = prefs.setdefault("browser", {})
    count = browser.get("session_restore_infobar_times_shown")
    if type(count) is not int or count < 3:
        browser["session_restore_infobar_times_shown"] = 3
    elif not changed:
        return

    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as staged:
        temporary = Path(staged.name)
        try:
            staged.write(json.dumps(prefs, separators=(",", ":")))
            staged.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    seed_preferences(Path(sys.argv[1]), Path(sys.argv[2]))

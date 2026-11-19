"""Seed preferences before Chrome starts on a private desktop."""

import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def seed_preferences(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        prefs = json.loads(path.read_text())
    except FileNotFoundError:
        prefs = {}

    prefs.setdefault("signin", {}).update(allowed=False, allowed_on_next_startup=False)
    prefs.setdefault("sync", {})["requested"] = False
    prefs["credentials_enable_service"] = False
    prefs.setdefault("autofill", {}).update(profile_enabled=False, credit_card_enabled=False)
    # Chromium stops offering the session-restore infobar after three shows.
    browser = prefs.setdefault("browser", {})
    count = browser.get("session_restore_infobar_times_shown")
    if type(count) is not int or count < 3:
        browser["session_restore_infobar_times_shown"] = 3

    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as staged:
        temporary = Path(staged.name)
        try:
            json.dump(prefs, staged)
            staged.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    seed_preferences(Path(sys.argv[1]))

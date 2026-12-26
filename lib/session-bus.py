"""Build the private D-Bus activation directory in XDG search order."""
import os
from pathlib import Path
import re
import sys

# Filter the declared bus name. A service file may have an unrelated filename.
denied = re.compile(
    rb"^[ \t]*Name[ \t]*=[ \t]*(?:org\.freedesktop\.(?:systemd1|secrets|impl\.portal\.Secret)"
    rb"|org\.gnome\.keyring(?:\.[^\s]+)?)[ \t]*\r?$", re.MULTILINE
)


def link_services(destination, roots):
    destination.mkdir(exist_ok=True)
    for root in roots:
        for entry in (Path(root) / "dbus-1/services").glob("*.service"):
            link = destination / entry.name
            if (entry.name.startswith(".") or entry.name == "org.freedesktop.systemd1.service"
                    or link.is_symlink() or not entry.is_file()):
                continue
            if not denied.search(entry.read_bytes()):
                link.symlink_to(entry)


def prepare(destination):
    env = os.environ
    roots = (env["XDG_RUNTIME_DIR"], env["XDG_DATA_HOME"], *env["XDG_DATA_DIRS"].split(":"), "/var/lib/snapd")
    link_services(destination, roots)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))

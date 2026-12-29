"""Prepare private desktop defaults before D-Bus or any application starts."""
import os
from pathlib import Path
import re
import sys
import tempfile

LIB = Path(__file__).resolve().parent
CONFIG = LIB.parent / "config"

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


def office_defaults(config):
    # Publish all defaults together and leave existing profiles alone.
    profile = config / "libreoffice"
    if profile.exists() or profile.is_symlink():
        return
    config.mkdir(parents=True, exist_ok=True)
    source = CONFIG / "libreoffice-preferences.xcu"
    with tempfile.TemporaryDirectory(dir=config, prefix=".libreoffice.") as temporary:
        staging = Path(temporary) / "profile"
        user = staging / "4/user"
        user.mkdir(parents=True)
        (user / "registrymodifications.xcu").write_bytes(source.read_bytes())
        if not profile.exists() and not profile.is_symlink():
            staging.rename(profile)


def migrate(personal, generated, wrapper):
    """Preserve edits to old generated launchers without pinning the runtime path."""
    try:
        if personal.is_symlink() or not personal.is_file():
            return
        original = personal.read_bytes()
    except (FileNotFoundError, PermissionError):
        return  # An inaccessible personal entry must not prevent login.
    if original == generated:
        personal.unlink()
        return
    pattern = rb"^(Exec|TryExec)=" + re.escape(wrapper) + rb"(?=[ \t]|$)"
    portable = re.sub(pattern, rb"\1=google-chrome", original, flags=re.MULTILINE)
    if portable != original:
        with tempfile.NamedTemporaryFile(dir=personal.parent, delete=False) as staged:
            path = Path(staged.name)
            try:
                staged.write(portable)
                staged.close()
                path.chmod(personal.stat().st_mode)
                path.replace(personal)
            finally:
                path.unlink(missing_ok=True)


def launchers(runtime, data, vendor=Path("/usr/share/applications")):
    commands = runtime / "bin"
    entries = runtime / "share/applications"
    commands.mkdir()
    entries.mkdir(parents=True)
    (commands / "sudo").symlink_to(LIB / "sudo")
    (commands / "chrome-temp").symlink_to(LIB / "chrome-launch")
    wrapper = os.fsencode(commands / "google-chrome")
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "com.google.Chrome"):
        (commands / name).symlink_to(LIB / "chrome-launch")
        entry = vendor / (name + ".desktop")
        if not os.access(entry, os.R_OK):
            continue
        # Change just the executable. Keep vendor URL field codes and actions.
        contents = re.sub(rb"^(Exec|TryExec)=[^ \t\n]+", rb"\1=" + wrapper, entry.read_bytes(), flags=re.MULTILINE)
        (entries / entry.name).write_bytes(contents)
        migrate(data / "applications" / entry.name, contents, wrapper)


def openbox_config(runtime):
    # Commit on Tab. The interactive switcher can miss a rapid Alt release.
    source = Path("/etc/xdg/openbox/rc.xml").read_bytes()
    config, count = re.subn(rb'(<action name="(?:NextWindow|PreviousWindow)">)',
                            rb'\1<interactive>no</interactive>', source)
    if not count:
        raise RuntimeError("Unsupported Openbox config. Remove the OWNDESK_SESSION override to use XFCE.")
    (runtime / "openbox-rc.xml").write_bytes(config)


def prepare(runtime):
    env = os.environ
    if (runtime / "openbox").exists():
        openbox_config(runtime)
    launchers(runtime, Path(env["XDG_DATA_HOME"]))
    (runtime / "config").symlink_to(CONFIG / "session-config")
    (runtime / "dconf-profile").symlink_to(CONFIG / "chooser-profile")
    try:
        office_defaults(Path(env["XDG_CONFIG_HOME"]))
    except OSError:
        print("Could not seed LibreOffice preferences.", file=sys.stderr)
    roots = (env["XDG_RUNTIME_DIR"], env["XDG_DATA_HOME"], *env["XDG_DATA_DIRS"].split(":"), "/var/lib/snapd")
    link_services(runtime / "dbus-services", roots)
    config = runtime / "session-bus.conf"
    config.write_bytes((CONFIG / config.name).read_bytes())
    return config


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))

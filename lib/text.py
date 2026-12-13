"""Paste text through a temporary CLIPBOARD owner and restore the previous one."""

import ctypes as C
import marshal
import os
import re
import select
import subprocess
import sys
from contextlib import contextmanager


TERMINALS = {
    "xfce4-terminal", "gnome-terminal", "gnome-terminal-server", "org.gnome.console",
    "kgx", "konsole", "mate-terminal", "lxterminal", "tilix", "terminator", "xterm",
    "kitty", "alacritty", "org.wezfurlong.wezterm", "wezterm", "st-256color",
}
SELECTION_METADATA = {
    "TARGETS", "TIMESTAMP", "MULTIPLE", "SAVE_TARGETS", "INCR",
    "DELETE", "INSERT_SELECTION", "INSERT_PROPERTY",
}


def bind(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype = result
    function.argtypes = arguments
    return function


def clipboard_owner():
    x11 = C.CDLL("libX11.so.6")
    open_display = bind(x11, "XOpenDisplay", C.c_void_p, C.c_char_p)
    close_display = bind(x11, "XCloseDisplay", C.c_int, C.c_void_p)
    atom = bind(x11, "XInternAtom", C.c_ulong, C.c_void_p, C.c_char_p, C.c_int)
    owner = bind(x11, "XGetSelectionOwner", C.c_ulong, C.c_void_p, C.c_ulong)
    display = open_display(None)
    if not display:
        raise RuntimeError("Could not open the desktop display.")
    try:
        return owner(display, atom(display, b"CLIPBOARD", False))
    finally:
        close_display(display)


def save_clipboard():
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    found, targets = clipboard.wait_for_targets()
    if not found:
        raise RuntimeError("Could not read the previous clipboard targets.")
    entries = []
    for target in targets:
        name = target.name()
        if name not in SELECTION_METADATA:
            data = clipboard.wait_for_contents(target)
            if data is None or data.get_length() < 0:
                raise RuntimeError(f"Could not save clipboard target {name}.")
            entries.append((name, data.get_data_type().name(), data.get_format(), data.get_data() or b""))
    return entries


@contextmanager
def offer(entries, lost, requested=None):
    # Keep GTK's selection negotiation and large transfers. This owner
    # lives until the next copy, so use its existing GTK bindings throughout.
    class Target(C.Structure):
        _fields_ = [("target", C.c_char_p), ("flags", C.c_uint), ("info", C.c_uint)]

    gtk, gdk = C.CDLL("libgtk-3.so.0"), C.CDLL("libgdk-3.so.0")
    init = bind(gtk, "gtk_init_check", C.c_int, C.c_void_p, C.c_void_p)
    if not init(None, None):
        raise RuntimeError("Could not open the desktop display.")
    clear_clipboard = bind(gtk, "gtk_clipboard_clear", None, C.c_void_p)
    atom = bind(gdk, "gdk_atom_intern", C.c_void_p, C.c_char_p, C.c_int)
    get_clipboard = bind(gtk, "gtk_clipboard_get", C.c_void_p, C.c_void_p)
    data_set = bind(gtk, "gtk_selection_data_set", None, C.c_void_p, C.c_void_p,
                    C.c_int, C.c_char_p, C.c_int)
    get_cb = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_uint, C.c_void_p)
    clear_cb = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p)
    set_targets = bind(gtk, "gtk_clipboard_set_with_data", C.c_int, C.c_void_p,
                       C.POINTER(Target), C.c_uint, get_cb, clear_cb, C.c_void_p)

    @get_cb
    def get_data(_clipboard, selection, index, _user_data):
        _, kind, fmt, data = entries[index]
        data_set(selection, atom(kind.encode(), False), fmt, data, len(data))
        if requested:
            requested()

    @clear_cb
    def clear(_clipboard, _user_data):
        nonlocal active
        if active:
            active = False
            lost()

    targets = (Target * len(entries))(*(Target(name.encode(), 0, i) for i, (name, *_data) in enumerate(entries)))
    clipboard = get_clipboard(atom(b"CLIPBOARD", False))
    active = True
    if not set_targets(clipboard, targets, len(entries), get_data, clear, None):
        raise RuntimeError("Could not set the desktop clipboard.")
    try:
        yield
    finally:
        if active:
            active = False
            clear_clipboard(clipboard)


def hold_clipboard(entries):
    gtk = C.CDLL("libgtk-3.so.0")
    with offer(entries, bind(gtk, "gtk_main_quit", None)):
        print("ready", flush=True)
        bind(gtk, "gtk_main", None)()


def restore_clipboard(entries):
    holder = subprocess.Popen([sys.executable, __file__, "_hold"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        with holder.stdin:
            marshal.dump(entries, holder.stdin)
        with holder.stdout:
            if select.select([holder.stdout], [], [], 5)[0] and holder.stdout.readline() == b"ready\n":
                # The owner serves selections until replaced or the desktop stops.
                return
        raise RuntimeError("Could not restore the previous clipboard.")
    except BaseException:
        holder.kill()
        holder.wait()
        raise


def watch_chrome_insert(text, pid, loop):
    """Keep the selection stable while Blink runs the page's paste handlers."""
    import dbus
    from dbus.mainloop.glib import DBusGMainLoop
    bus = None

    def changed(detail, _start, _count, value, *args, sender):
        if detail.startswith("insert") and value == text:
            try:
                owner = bus.call_blocking("org.freedesktop.DBus", "/org/freedesktop/DBus",
                                          "org.freedesktop.DBus", "GetConnectionUnixProcessID",
                                          "s", (sender,), timeout=.2)
            except dbus.DBusException:
                return
            if owner == pid:
                loop.quit()

    try:
        address = dbus.SessionBus().call_blocking(
            "org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress", "", (), timeout=.3)
        bus = dbus.bus.BusConnection(address, mainloop=DBusGMainLoop())
        bus.add_signal_receiver(changed, signal_name="TextChanged", sender_keyword="sender",
                                dbus_interface="org.a11y.atspi.Event.Object")
        bus.call_blocking("org.a11y.atspi.Registry", "/org/a11y/atspi/registry", "org.a11y.atspi.Registry",
                          "RegisterEvent", "sass", ("Object:TextChanged", [], ""), timeout=.5)
    except dbus.DBusException:
        # No event will arrive. Keep the same bound as for a transformed field.
        pass

    return bus


def paste(text):
    window = subprocess.check_output(["xdotool", "getactivewindow"]).strip()
    props = subprocess.check_output(["xprop", "-id", window, "WM_CLASS", "_NET_WM_PID"]).decode(errors="replace")
    classes = {name.lower() for name in re.findall(r'"([^"]+)"', props)}
    chord = "Ctrl+Shift+v" if classes & TERMINALS else "Ctrl+v"
    from gi.repository import GLib
    loop = GLib.MainLoop()
    chrome = False
    bus = None
    if classes & {"google-chrome", "google-chrome-stable", "chromium", "chromium-browser"}:
        if match := re.search(r"_NET_WM_PID.*?= (\d+)", props):
            chrome = True
            bus = watch_chrome_insert(text, int(match[1]), loop)
    previous = clipboard_owner()
    saved = save_clipboard() if previous else []
    if clipboard_owner() != previous:
        raise RuntimeError("The clipboard changed while preparing the paste. Retry the command.")
    received = False
    timer = GLib.timeout_add(5000, loop.quit)

    def requested():
        nonlocal timer, received
        if not received or not chrome:
            # A browser may mask, transform or cancel the paste. Native
            # clients may follow a request with further conversions.
            GLib.source_remove(timer)
            timer = GLib.timeout_add(2500 if chrome else 150, loop.quit)
            received = True

    try:
        with offer([("UTF8_STRING", "UTF8_STRING", 8, text.encode())], loop.quit, requested):
            # A slow clipboard owner can let another app take focus during selection negotiation.
            if subprocess.check_output(["xdotool", "getactivewindow"]).strip() != window:
                raise RuntimeError("The focused window changed. Check the foreground before retrying the paste.")
            subprocess.run(["xdotool", "key", "--clearmodifiers", chord], check=True)
            loop.run()
            if not received:
                raise RuntimeError("The focused window did not request the paste.")
    finally:
        if bus is not None:
            bus.close()
        if saved and not clipboard_owner():
            restore_clipboard(saved)


def main():
    # These helpers never draw a window.
    os.environ.setdefault("GDK_GL", "disable")
    action = sys.argv[1]
    if action == "_hold":
        hold_clipboard(marshal.load(sys.stdin.buffer))
        return
    if action != "paste":
        sys.exit(f"ERROR Unknown text action {action}")
    # The text arrives on stdin, since one argument cannot carry a large paste.
    text = sys.stdin.buffer.read().decode()
    if text:
        paste(text)


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, RuntimeError, UnicodeError, subprocess.CalledProcessError) as error:
        sys.exit(f"ERROR {error}")

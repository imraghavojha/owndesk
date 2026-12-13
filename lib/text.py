"""Paste text through a temporary CLIPBOARD owner and restore the previous one."""

import ctypes as C
import marshal
import os
import re
import select
import subprocess
import sys
import time


XCLIP = ("xclip", "-selection", "clipboard")
UTF8_ENV = {**os.environ, "LC_ALL": "C.UTF-8"}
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


def hold_clipboard(entries):
    # Keep GTK's selection negotiation and large transfers. This owner
    # lives until the next copy, so use its existing GTK bindings throughout.
    class Target(C.Structure):
        _fields_ = [("target", C.c_char_p), ("flags", C.c_uint), ("info", C.c_uint)]

    gtk, gdk = C.CDLL("libgtk-3.so.0"), C.CDLL("libgdk-3.so.0")
    init = bind(gtk, "gtk_init_check", C.c_int, C.c_void_p, C.c_void_p)
    if not init(None, None):
        raise RuntimeError("Could not open the desktop display.")
    run = bind(gtk, "gtk_main", None)
    quit_loop = bind(gtk, "gtk_main_quit", None)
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

    @clear_cb
    def clear(_clipboard, _user_data):
        quit_loop()

    targets = (Target * len(entries))(*(Target(name.encode(), 0, i) for i, (name, *_data) in enumerate(entries)))
    if not set_targets(get_clipboard(atom(b"CLIPBOARD", False)), targets, len(entries), get_data, clear, None):
        raise RuntimeError("Could not restore the previous clipboard.")
    print("ready", flush=True)
    run()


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


def watch_chrome_insert(text, pid):
    """Keep the selection stable while Blink runs the page's paste handlers."""
    import dbus
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib

    # Keep the bus alive across GTK clipboard backup and close it after the wait.
    loop = GLib.MainLoop()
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

    def wait(temporary, first_read):
        # An input may transform the value, mask it, or cancel the paste.
        # Never repeat the chord. The subscription ends with this helper.
        token = clipboard_owner()
        probe = {}
        reads = first_read.count(b"Waiting for selection request number")

        def inspect():
            import fcntl, termios, struct
            from pathlib import Path
            name = Path(f"/proc/{temporary.pid}/wchan").read_text().strip() if temporary.poll() is None else ""
            state = ["", "0", "pipe_write", "do_select", "do_poll", "poll_schedule_timeout.constprop.0",
                     "wait_woken", "ep_poll", "do_epoll_wait", "pipe_read"]
            size = struct.unpack("I", fcntl.ioctl(temporary.stderr, termios.FIONREAD, b"    "))[0]
            more = os.read(temporary.stderr.fileno(), size) if size else b""
            return [int(temporary.poll() is None), int(clipboard_owner()==token), state.index(name) if name in state else -1,
                    size, more.count(b"Waiting for selection request number")]

        def probe_clip():
            probe.update(first=reads, before=inspect())
            try:
                done = subprocess.run([*XCLIP, "-out", "-target", "UTF8_STRING"], capture_output=True, timeout=.25)
                probe["result"] = int(done.returncode==0 and done.stdout==text.encode())
            except subprocess.TimeoutExpired:
                probe["result"] = -1
            probe["after"] = inspect()

            def timeout():
                probe["timeout"] = 1
                loop.quit()
            GLib.timeout_add(650, timeout)
        GLib.timeout_add(2500, probe_clip)
        loop.run()
        if probe:
            import json
            probe["end"] = inspect()
            print(json.dumps(probe), flush=True)
        if bus is not None:
            bus.close()

    return wait


def wait_for_paste(temporary, wait):
    deadline = time.monotonic() + 5
    progress = b""
    received = False
    while (remaining := deadline - time.monotonic()) > 0:
        # GTK clients can follow a selection request with further conversions.
        interval = min(0.15, remaining) if received else remaining
        if not select.select([temporary.stderr], [], [], interval)[0]:
            if received:
                return
            break
        chunk = os.read(temporary.stderr.fileno(), 4096)
        if not chunk:
            raise RuntimeError("xclip lost ownership before the paste completed.")
        progress += chunk
        lines = progress.split(b"\n")
        progress = lines.pop()
        for line in lines:
            match = re.search(rb"Waiting for selection request number (\d+)", line)
            if match and int(match[1]) > 1:
                if wait:
                    return wait(temporary,chunk)
                received = True
    raise RuntimeError("The focused window did not finish requesting the paste.")


def paste(text):
    window = subprocess.check_output(["xdotool", "getactivewindow"]).strip()
    props = subprocess.check_output(["xprop", "-id", window, "WM_CLASS", "_NET_WM_PID"]).decode(errors="replace")
    classes = {name.lower() for name in re.findall(r'"([^"]+)"', props)}
    chord = "Ctrl+Shift+v" if classes & TERMINALS else "Ctrl+v"
    wait = None
    if classes & {"google-chrome", "google-chrome-stable", "chromium", "chromium-browser"}:
        if match := re.search(r"_NET_WM_PID.*?= (\d+)", props):
            wait = watch_chrome_insert(text, int(match[1]))
    previous = clipboard_owner()
    saved = save_clipboard() if previous else []
    if clipboard_owner() != previous:
        raise RuntimeError("The clipboard changed while preparing the paste. Retry the command.")
    with subprocess.Popen([*XCLIP, "-in", "-verbose"], env=UTF8_ENV, stdin=subprocess.PIPE,
                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as temporary:
        try:
            temporary.stdin.write(text.encode())
            temporary.stdin.close()
            for _ in range(100):
                if clipboard_owner() != previous:
                    break
                if temporary.poll() is not None:
                    raise RuntimeError("xclip could not set the desktop clipboard.")
                time.sleep(0.01)
            else:
                raise RuntimeError("xclip did not take ownership of the desktop clipboard.")
            # A slow clipboard owner can let another app take focus during selection negotiation.
            if subprocess.check_output(["xdotool", "getactivewindow"]).strip() != window:
                raise RuntimeError("The focused window changed. Check the foreground before retrying the paste.")
            subprocess.run(["xdotool", "key", "--clearmodifiers", chord], check=True)
            wait_for_paste(temporary, wait)
        finally:
            if temporary.poll() is None:
                temporary.kill()
                temporary.wait()
            if saved and not clipboard_owner():
                restore_clipboard(saved)


def main():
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

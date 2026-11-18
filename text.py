"""Type through the X11 keymap or temporarily paste through CLIPBOARD."""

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


def in_keymap(text):
    keymap = subprocess.check_output(["xmodmap", "-pk"])
    decode = bind(C.CDLL("libxkbcommon.so.0"), "xkb_keysym_to_utf32", C.c_uint32, C.c_uint32)
    characters = {decode(int(symbol, 16)) for symbol in re.findall(rb"0x[0-9a-f]+", keymap)}
    return all((character.isprintable() or character == "\t") and ord(character) in characters
               for character in text)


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


def gtk_clipboard():
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
    return Gdk, Gtk, Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)


def save_clipboard():
    _, _, clipboard = gtk_clipboard()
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
    _, Gtk, _ = gtk_clipboard()
    # GTK handles selection negotiation and large payloads. GI omits the setter
    # that accepts arbitrary targets, so bind this part of GTK's C API directly.
    class Target(C.Structure):
        _fields_ = [("target", C.c_char_p), ("flags", C.c_uint), ("info", C.c_uint)]

    gtk, gdk = C.CDLL("libgtk-3.so.0"), C.CDLL("libgdk-3.so.0")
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
        Gtk.main_quit()

    targets = (Target * len(entries))(*(Target(name.encode(), 0, i) for i, (name, *_data) in enumerate(entries)))
    if not set_targets(get_clipboard(atom(b"CLIPBOARD", False)), targets, len(entries), get_data, clear, None):
        raise RuntimeError("Could not restore the previous clipboard.")
    print("ready", flush=True)
    Gtk.main()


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


def wait_for_paste(temporary):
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
                received = True
    raise RuntimeError("The focused window did not finish requesting the paste.")


def paste(text):
    window = subprocess.check_output(["xdotool", "getactivewindow"]).strip()
    wm_class = subprocess.check_output(["xprop", "-id", window, "WM_CLASS"]).decode(errors="replace")
    classes = {name.lower() for name in re.findall(r'"([^"]+)"', wm_class)}
    chord = "Ctrl+Shift+v" if classes & TERMINALS else "Ctrl+v"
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
            subprocess.run(["xdotool", "key", "--clearmodifiers", chord], check=True)
            wait_for_paste(temporary)
        finally:
            if temporary.poll() is None:
                temporary.kill()
                temporary.wait()
            if saved and not clipboard_owner():
                restore_clipboard(saved)


def type_text(text):
    if in_keymap(text):
        result = subprocess.run(["xdotool", "type", "--clearmodifiers", "--", text],
                                env=UTF8_ENV, stderr=subprocess.PIPE)
        if result.returncode or result.stderr:
            raise RuntimeError(result.stderr.decode(errors="replace").strip() or "xdotool type failed.")
        return
    # Keep tabs as navigation keys even when a field needs clipboard input.
    for index, field in enumerate(text.split("\t")):
        if index:
            subprocess.run(["xdotool", "key", "--clearmodifiers", "Tab"], check=True)
        if field:
            paste(field)


def main():
    action = sys.argv[1]
    if action == "_hold":
        hold_clipboard(marshal.load(sys.stdin.buffer))
        return
    text = sys.argv[2]
    if not text:
        return
    if action == "type":
        type_text(text)
    else:
        paste(text)


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, RuntimeError, UnicodeError, subprocess.CalledProcessError) as error:
        sys.exit(f"ERROR {error}")

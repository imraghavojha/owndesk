"""Synthetic GTK target. The driver gets key events, the observer gets the saved text and pixels."""
from pathlib import Path
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

path = Path(sys.argv[1])
color = sys.argv[2]
window = Gtk.Window(title=path.stem)
window.set_default_size(970, 640)
layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
entry = Gtk.Entry()
entry.set_name("primary")
layout.pack_start(entry, False, False, 0)
area = Gtk.EventBox()
area.set_name("field")
layout.pack_start(area, True, True, 0)
style = Gtk.CssProvider()
Gtk.StyleContext.add_provider_for_screen(window.get_screen(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
window.add(layout)


def changed(field):
    text = field.get_text()
    staged = path.with_suffix(".tmp")
    staged.write_text(text)
    staged.replace(path)
    # An independent visible acknowledgement for each keystroke.
    background = color if len(text) % 2 == 0 else (int(color, 16) ^ 0xffffff).to_bytes(3).hex()
    style.load_from_data(f"#field {{background-color: #{background};}}".encode())


def popup(_, event):
    key = Gdk.keyval_name(event.keyval)
    if key not in ("F2", "F3"):
        return False
    dialog = Gtk.Dialog(title="Transient test", transient_for=window, modal=True)
    dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
    dialog.connect("response", lambda d, _response: d.destroy())
    dialog.show_all()
    if key == "F2":
        GLib.timeout_add(350, dialog.destroy)
    return True


entry.connect("changed", changed)
window.connect("destroy", Gtk.main_quit)
window.connect("key-press-event", popup)
changed(entry)
window.show_all()
entry.grab_focus()
Gtk.main()

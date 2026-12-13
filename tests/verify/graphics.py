"""Verify the actual GDK visuals and an application GL context after startup, outside timed samples."""
import json
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk

screen = Gdk.Screen.get_default()
system = screen.get_system_visual()
rgba = screen.get_rgba_visual()
context = screen.get_root_window().create_gl_context()
context.realize()
context.make_current()
version = context.get_version()
assert system.get_depth() == 24 and rgba.get_depth() == 32 and version[0] >= 3
settings = Gtk.Settings.get_default()
print(json.dumps(dict(system_depth=system.get_depth(), rgba_depth=rgba.get_depth(),
                      blink=settings.get_property("gtk-cursor-blink"),
                      blink_ms=settings.get_property("gtk-cursor-blink-time"),
                      blink_timeout_s=settings.get_property("gtk-cursor-blink-timeout"),
                      gl=list(version), size=[screen.get_width(), screen.get_height()])))

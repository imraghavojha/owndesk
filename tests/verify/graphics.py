"""Verify the actual GDK visuals and an application GL context after startup, outside timed samples."""
import json
import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

screen = Gdk.Screen.get_default()
system = screen.get_system_visual()
rgba = screen.get_rgba_visual()
context = screen.get_root_window().create_gl_context()
context.realize()
context.make_current()
version = context.get_version()
assert system.get_depth() == 24 and rgba.get_depth() == 32 and version[0] >= 3
print(json.dumps(dict(system_depth=system.get_depth(), rgba_depth=rgba.get_depth(),
                      gl=list(version), size=[screen.get_width(), screen.get_height()])))

"""Check window lookup while a GTK dialog's main loop is busy."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import gi

gi.require_version("Atk", "1.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Atk, GLib, Gtk

dialog = Gtk.Dialog(title="Save As")
# Writer exposes document text through these two roles.
for role, text in ((Atk.Role.HEADING, "Title text"), (Atk.Role.PARAGRAPH, "Body text")):
    entry = Gtk.Entry(text=text)
    entry.get_accessible().set_role(role)
    dialog.get_content_area().add(entry)
dialog.show_all()
helper = Path(__file__).resolve().parents[1] / "mcp/accessibility.py"
args = [sys.executable, "-IB", helper, str(os.getpid()), "1", "0", "0", "1280", "800", "5", "Save As"]
context = GLib.MainContext.default()


def observe(worker, busy_seconds, args=args):
    reply = worker.submit(subprocess.check_output, args, text=True, timeout=3)
    time.sleep(busy_seconds)
    while not reply.done():
        context.iteration(False)
        time.sleep(.001)
    rows = json.loads(reply.result())
    return "\n".join(label for label, _, _ in rows) if isinstance(rows, list) else rows


with ThreadPoolExecutor(1) as worker:
    # Wait for registration before simulating a file chooser blocking GTK.
    for _ in range(10):
        if 'dialog "Save As"' in observe(worker, 0):
            break
    else:
        raise AssertionError("GTK did not register the dialog")
    output = observe(worker, .65)
    assert 'dialog "Save As"' in output, output
    # LibreOffice titles a dialog "Save Document?" in X11 and "Warning" for accessibility.
    output = observe(worker, 0, [*args[:-1], "Save Document?"])
    assert 'dialog "Save As"' in output, output
    # The same dialog is found by its place on screen when another window has the focus.
    output = observe(worker, 0, [*args[:4], "0", *args[5:-1], "Save Document?"])
    assert 'dialog "Save As"' in output, output
    # A window of the same process elsewhere on screen, with no accessible tree, matches nothing.
    elsewhere = [*args[:4], "0", "640", "400", *args[7:10], "Preview"]
    assert observe(worker, 0, elsewhere) == "No matching accessible window.", observe(worker, 0, elsewhere)
    # A matching title is enough, wherever the window is.
    assert 'dialog "Save As"' in observe(worker, 0, [*args[:4], "0", "640", "400", *args[7:]])
    # Two windows in the same place and neither with the title: no guess is made.
    second = Gtk.Dialog(title="Other")
    second.show_all()
    for _ in range(10):
        if 'dialog "Other"' in observe(worker, 0, [*args[:-1], "Other"]):
            break
    else:
        raise AssertionError("GTK did not register the second dialog")
    neither = observe(worker, 0, [*args[:4], "0", *args[5:-1], "Neither"])
    assert neither == "No matching accessible window.", neither
    second.destroy()
    output = observe(worker, 0, [*args[:9], "40", "Save As"])
    assert 'heading "" value="Title text"' in output and 'paragraph "" value="Body text"' in output, output
    # A clipped value must not look like the end of a document.
    entry.set_text("漢" * 640)
    entry.get_accessible().set_name("n" * 164)
    output = observe(worker, 0, [*args[:9], "40", "Save As"])
    assert "of 640 characters]" in output and "of 164 characters]" in output, output
    assert "漢" * 513 not in output and "n" * 161 not in output

    # Keep selectable menus readable when they are opened.
    bar, item, submenu = Gtk.MenuBar(), Gtk.MenuItem(label="File"), Gtk.Menu()
    submenu.append(Gtk.MenuItem(label="Reopen"))
    item.set_submenu(submenu)
    bar.append(item)
    dialog.get_content_area().add(bar)
    dialog.show_all()
    full = [*args[:9], "40", "Save As"]
    output = observe(worker, 0, full)
    assert 'menu "File"' in output and 'Reopen' not in output, output
    x, y, w, h = item.get_accessible().get_extents(Atk.CoordType.SCREEN)
    subprocess.run(["xdotool", "mousemove", str(x + w // 2), str(y + h // 2), "click", "1"], check=True)
    output = observe(worker, 0, full)
    assert 'menu item "Reopen"' in output, output
    submenu.popdown()
    print("PASS busy GTK dialog lookup, document text and visible menu items")

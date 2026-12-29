"""Two ordinary toolkit entries. Only the grader knows the inputs to send."""
import hashlib
import json
from pathlib import Path
import sys

TOOLKITS = ("gtk", "tk")


def color(tag, data):
    # Each painted receipt depends on the entire submission history.
    return hashlib.sha256(tag.encode() + data).hexdigest()[:6]


def receipts(ticket):
    data = b""
    for text in (ticket.item, f"Follow up on {ticket.tag} by noon.", "Zürich 東京"):
        data += (json.dumps([["decoy", "target"], ticket.tag, text]) + "\n").encode()
        yield text, data


def gtk(tag, top, events, submit):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    window = Gtk.Window(title=tag)
    window.set_wmclass(tag, tag)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24, margin=32)
    window.add(box)
    target, decoy = Gtk.Entry(), Gtk.Entry(text=tag)
    for field in (target, decoy) if top else (decoy, target):
        field.set_size_request(480, 48)
        box.add(field)
    style = Gtk.CssProvider()
    target.get_style_context().add_provider(style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def paint(rgb):
        style.load_from_data(f"entry {{background: #{rgb}; transition: none;}}".encode())

    def commit(entry):
        paint(submit(decoy.get_text(), entry.get_text()))
        entry.set_text("")

    decoy.connect("focus-in-event", lambda *_: events.append("decoy"))
    target.connect("button-press-event", lambda *_: events.append("target"))
    target.connect("activate", commit)
    paint(color(tag, b""))
    decoy.grab_focus()
    window.show_all()
    Gtk.main()


def tk(tag, top, events, submit):
    import tkinter as ui

    window = ui.Tk(className=tag)
    window.title(tag)
    target, decoy = ui.Entry(window, bg="#" + color(tag, b"")), ui.Entry(window)
    decoy.insert(0, tag)
    for field in (target, decoy) if top else (decoy, target):
        field.pack(padx=32, pady=16, ipady=16, ipadx=150)

    def commit(_):
        target.configure(bg="#" + submit(decoy.get(), target.get()))
        target.delete(0, ui.END)

    decoy.bind("<FocusIn>", lambda _: events.append("decoy"))
    target.bind("<Button-1>", lambda _: events.append("target"))
    target.bind("<Return>", commit)
    decoy.focus_set()
    window.mainloop()


if __name__ == "__main__":
    toolkit, tag = sys.argv[1:]
    output = Path.home() / (tag + ".jsonl")
    output.touch(exist_ok=False)
    events = []

    def submit(decoy, text):
        with output.open("a") as log:
            print(json.dumps([events, decoy, text]), file=log)
        return color(tag, output.read_bytes())

    (gtk if toolkit == "gtk" else tk)(tag, int(tag[1]) % 2, events, submit)

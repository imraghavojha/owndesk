"""A native entry widget. The driver can only see results via files."""
from pathlib import Path
import sys
import tkinter as tk

target = Path(sys.argv[1])
root = tk.Tk()
root.geometry("480x200+100+100")
root.title("Paired input")
entry = tk.Entry(root)
entry.pack(pady=40, fill="x")


def focus(event):
    target.with_suffix(".ready").touch()


def submit(event):
    value = entry.get()
    entry.delete(0, "end")
    root.title("Recorded " + value)
    with target.open("a") as out:
        print(value, file=out)


entry.bind("<FocusIn>", focus)
entry.bind("<Return>", submit)
root.after(200, entry.focus_force)
root.mainloop()

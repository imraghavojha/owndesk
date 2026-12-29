"""Fixed public MCP actions; only waits, fault injection and grading are out-of-band."""
import os
from pathlib import Path
import shlex
import signal

from client import locate, until
from fields import TOOLKITS, color, receipts
from metrics import Failure, HOME, milliseconds, now, require
from site_fixture import digest

NATIVE = {"native", "unicode", "recovery", "queue"}
TASKS = ("idle", "native", "form", "tools", "mixed", "unicode", "recovery", "return", "queue")


def setup(ticket, task):
    if task in NATIVE or task == "mixed":
        ticket.note = HOME / f"{ticket.tag}.txt"
        ticket.note.touch(exist_ok=False)
    if task == "unicode":
        ticket.decoy = HOME / f"{ticket.tag}-hold.txt"
        ticket.decoy.write_text("do not change\n")


def file_grade(row, name, file, text):
    """A GTK editor may add one final LF. Everything else must match."""
    data = text.encode()
    proof = row.setdefault("files", {})[name] = dict(expected=digest(data))

    def matches():
        if not file.is_file():
            return False
        actual = file.read_bytes()
        if actual == data + b"\n":
            actual = actual[:-1]
            proof["final_lf"] = True
        proof.update(observed=digest(actual), bytes=len(actual))
        return actual == data
    until(matches, "saved-" + name)


def interrupt(desk, path, row):
    """Kill just the synthetic editor that owns this verified window."""
    desk.focus(path.name)
    wid = desk.read("xdotool", "getactivewindow").strip()
    pid = int(desk.read("xdotool", "getwindowpid", wid))
    handle = os.pidfd_open(pid)
    try:
        proc = Path("/proc", str(pid))
        args = (proc / "cmdline").read_bytes().split(b"\0")
        require(proc.stat().st_uid == os.getuid() and (proc / "exe").samefile("/usr/bin/mousepad")
                and os.fsencode(path) in args, "fault-target")
        signal.pidfd_send_signal(handle, signal.SIGKILL)
        until(lambda: not desk.read("xdotool", "getwindowname", wid), "fault-window")
        row["editor_exit"] = True
    finally:
        os.close(handle)


def native(desk, ticket, row, start):
    path, task = ticket.note, row["task"]
    desk.launch(path)
    first = ticket.item
    if task == "unicode":
        desk.launch(ticket.decoy)
        desk.keys("alt+Tab", stage="switch")
        desk.focus(path.name)
        first += " Zürich 東京 Δ ₹ 🙂"
    row["ready_ms"] = milliseconds(start)
    desk.keys((first,), "ctrl+s", stage="draft")
    file_grade(row, "draft", path, first)
    row["input_ms"] = milliseconds(start)
    if task == "recovery":
        interrupt(desk, path, row)
        desk.launch(path)
    desk.focus(path.name)
    desk.keys("ctrl+End", "Return", (ticket.qty,), "ctrl+s", stage="finish")
    file_grade(row, "note", path, first + "\n" + ticket.qty)
    if task == "unicode":
        desk.keys("alt+Tab", stage="check-other")
        desk.focus(ticket.decoy.name)
        desk.keys("ctrl+s", stage="save-other")
        file_grade(row, "decoy", ticket.decoy, "do not change")
        require("*" not in desk.read("xdotool", "getactivewindow", "getwindowname"), "dirty-decoy")


def web_ready(desk, ticket, stage):
    until(lambda: stage in ticket.ready, "page-" + stage, 15)
    desk.focus(stage + " " + ticket.tag, 3)


def posts(ticket, expected):
    evidence = ticket.grade()
    require(not evidence["wrong_profile"], "profile-crossed")
    require(not evidence["untrusted"], "untrusted-input")
    require([p["action"] for p in evidence["posts"]] == expected
            and all(p["exact"] for p in evidence["posts"]), "post")


def download(desk, ticket, row):
    base = HOME / "Downloads"
    folder = base if desk.t3 else base / "owndesk" / desk.desk
    path = folder / f"{ticket.tag}.csv"
    evidence = row["download"] = dict(expected=digest(ticket.csv))

    def verified():
        if not path.is_file() or path.is_symlink():
            return False
        data = path.read_bytes()
        evidence.update(observed=digest(data), bytes=len(data))
        if data != ticket.csv:
            return False
        # A Chrome rename can land between a directory scan and a read.
        # Count after observing the payload, never reuse a pre-read zero.
        evidence["count"] = len(list(base.rglob(ticket.tag + "*.csv")))
        return evidence["count"] > 0
    until(verified, "download", 15)
    require(evidence["count"] == ticket.downloads == 1, "duplicate-download")


def fields(desk, ticket, row, start):
    args = ["/usr/bin/python3", "-I", str(Path(__file__).with_name("fields.py")), row["task"], ticket.tag]
    if desk.t3:
        desk.text("launch", "fields", command=shlex.join(args))
    else:
        desk.python(f"launch(*{args!r}, wait=0)", "fields")

    def see(rgb):
        return until(lambda: locate(desk, tuple(bytes.fromhex(rgb))), "missing-frame")

    x, y = see(color(ticket.tag, b""))
    row["ready_ms"] = milliseconds(start)
    if desk.t3:
        desk.text("click", "pointer", x=x, y=y)
    else:
        desk.python(f"pyautogui.click({x}, {y})", "pointer")
    row["input_ms"] = milliseconds(start)
    output = HOME / (ticket.tag + ".jsonl")
    row["receipts"] = []
    for text, data in receipts(ticket):
        begin = now()
        desk.keys((text,), "Return", stage="submit")
        rgb = color(ticket.tag, data)
        see(rgb)
        receipt = dict(ms=milliseconds(begin), color=rgb, observed=digest(output.read_bytes()))
        row["receipts"].append(receipt)
        require(receipt["observed"] == digest(data), "wrong-receipt")


def work(desk, ticket, row, site, start):
    task = row["task"]
    if task in TOOLKITS:
        return fields(desk, ticket, row, start)
    if task == "idle":
        return
    if task in NATIVE:
        return native(desk, ticket, row, start)
    path = {"mixed": "copy", "return": "start", "visit": "visit"}.get(task, "form")
    url = site.url(ticket, path)
    browser = task == "tools" and not desk.t3
    if browser:
        desk.python(f"p=browser()\np.goto({url!r})\np.bring_to_front()", "web")
    else:
        desk.open_url(url)
    if task == "visit":
        until(lambda: ticket.remembered is not None, "return-navigation", 15)
        path = "resume" if ticket.remembered else "identify"
    web_ready(desk, ticket, path)
    row["ready_ms"] = milliseconds(start)
    if task == "mixed":
        desk.keys("ctrl+a", "ctrl+c", stage="copy")
        until(lambda: desk.read("xclip", "-o", "-selection", "clipboard") == ticket.receipt, "copy")
        until(lambda: ticket.grade()["copies"], "copy-event")
        require(ticket.grade()["copies"] == [dict(trusted=True, focused=True, full=True)], "copy-source")
        row["input_ms"] = milliseconds(start)
        desk.launch(ticket.note)
        desk.keys("ctrl+v", "ctrl+s", stage="transfer")
        file_grade(row, "dispatch", ticket.note, ticket.receipt)
        return
    value = {"start": ticket.tag, "identify": ticket.tag, "resume": ticket.qty}.get(path, ticket.item)
    if browser:
        desk.python(f"p.get_by_label('Product').fill({value!r})", "product")
    else:
        desk.keys((value,), stage="first")
    until(lambda: path in ticket.first, "input-" + path)
    row["input_ms"] = milliseconds(start)
    if task == "return":
        desk.keys("Return", stage="join")
        web_ready(desk, ticket, "enrolled")
        return posts(ticket, ["join"])
    if task == "visit":
        extra = ["Tab", (ticket.qty,)] if path == "identify" else []
        desk.keys(*extra, "Return", stage="confirm")
        web_ready(desk, ticket, "confirmed")
        return posts(ticket, ["join", "confirm"])
    if browser:
        desk.python(f"""p.get_by_label('Quantity').fill({ticket.qty!r})
p.get_by_label('Priority').check()
p.get_by_role('button', name='Place order').click()""", "submit")
    else:
        desk.keys("Tab", (ticket.qty,), "Tab", "space", "Tab", "Return", stage="submit")
    web_ready(desk, ticket, "receipt")
    posts(ticket, ["order"])
    if browser:
        desk.python("p.get_by_role('link', name='Download CSV').click()", "download")
    else:
        desk.keys("Return", stage="download")
    download(desk, ticket, row)

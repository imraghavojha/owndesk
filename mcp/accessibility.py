"""Read one bounded AT-SPI tree on the private desktop's bus."""

from contextlib import suppress
import json
import sys
from time import monotonic, sleep

import dbus

# Wire values from AtspiCoordType and AtspiStateType (atspi-constants.h).
# GetState returns 32-bit words, least significant word first.
SCREEN, WINDOW = 0, 1
ACTIVE, EDITABLE, EXPANDED, FOCUSED = 1, 7, 10, 12
SELECTABLE, SELECTED, SENSITIVE, SHOWING = 22, 23, 24, 25
DETAIL_STATES = {
    ACTIVE: "active", FOCUSED: "focused", EDITABLE: "editable", 4: "checked",
    SELECTED: "selected", EXPANDED: "expanded", 5: "collapsed", 16: "modal",
}

DBUS = "org.freedesktop.DBus"
AX = "org.a11y.atspi."
ROOT = "/org/a11y/atspi/accessible/root"
REGISTRY = (AX + "Registry", ROOT)


def connect():
    session = dbus.SessionBus()
    address = session.call_blocking("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus",
                                    "GetAddress", "", (), timeout=.2)
    return dbus.bus.BusConnection(address)


def call(node, method, signature="", args=(), *, timeout=.12):
    interface, _, name = method.rpartition(".")
    if not interface.startswith(DBUS):
        interface = AX + (interface or "Accessible")
    return bus.call_blocking(*node, interface, name, signature, args, timeout=timeout)


def prop(node, key, timeout=.12):
    interface, _, name = key.rpartition(".")
    args = (AX + (interface or "Accessible"), name)
    return call(node, DBUS + ".Properties.Get", "ss", args, timeout=timeout)


def children(node, limit, deadline=float("inf"), timeout=.12):
    count = prop(node, "ChildCount", timeout)
    if not count:
        return [], False
    if count <= limit:
        with suppress(dbus.DBusException):
            return call(node, "GetChildren", timeout=timeout), False
    # A spreadsheet may expose millions of cells. Never fetch the whole collection.
    found = []
    for index in range(min(count, limit)):
        if monotonic() >= deadline:
            break
        with suppress(dbus.DBusException):
            child = call(node, "GetChildAtIndex", "i", (index,), timeout=timeout)
            if child[0]:
                found.append(child)
    return found, len(found) < count


def first_cells(node, deadline):
    # Calc can expose billions of cells. Keep the original horizontal
    # sample, then cover the first few entries under the headers too.
    with suppress(dbus.DBusException):
        if prop(node, "Table.NColumns") >= COLLECTION_LIMITS["table"]:
            for row in range(1, min(4, prop(node, "Table.NRows"))):
                for col in range(4):
                    if monotonic() >= deadline:
                        return
                    child = call(node, "Table.GetAccessibleAt", "ii", (row, col))
                    if child[0]:
                        yield child


def has(state, flag):
    word, bit = divmod(flag, 32)
    return word < len(state) and state[word] & (1 << bit)


def extents(node, coord_type):
    return call(node, "Component.GetExtents", "u", (coord_type,))


def find_window(pid, title, focused, origin):
    # Ask only the matching application. On Ubuntu 24.04, loading every
    # application's AT-SPI cache can crash Calc on a later read after import.
    for app in call(REGISTRY, "GetChildren")[:100]:
        with suppress(dbus.DBusException):
            args = (app[0],)
            if call((DBUS, "/org/freedesktop/DBus"), DBUS + ".GetConnectionUnixProcessID", "s", args) != pid:
                continue
            # X11 can map a file chooser while GTK is still busy opening it.
            gtk = (prop(app, "Application.ToolkitName", 2) or "").casefold() == "gtk"
            relative = gtk and (prop(app, "Application.Version") or "").startswith("4.")
            nodes, _ = children(app, 100, timeout=2)
            windows = [node for node in nodes if has(call(node, "GetState"), SHOWING)]
            titled = [node for node in windows if prop(node, "Name") == title]
            if len(titled) == 1:
                return titled[0], relative
            candidates = titled or windows
            if focused:
                active = [node for node in candidates if has(call(node, "GetState"), ACTIVE)]
                if len(active) == 1:
                    return active[0], relative
            if not relative:
                matches = []
                for node in candidates:
                    with suppress(dbus.DBusException):
                        if extents(node, SCREEN)[:2] == origin:
                            matches.append(node)
                if len(matches) == 1:
                    return matches[0], relative
            break
    return None, False


CONTAINERS = {"animation", "filler", "icon", "image", "label", "panel", "scroll pane",
              "section", "separator", "split pane", "table cell", "unknown", "viewport"}
COLLECTION_LIMITS = {"list": 8, "list box": 8, "table": 24, "tree table": 24}


def excerpt(value, total):
    text = json.dumps(value, ensure_ascii=False)
    if len(value) < total:
        text += f" [first {len(value)} of {total} characters]"
    return text


def describe(node, state, role, name, coord_type, offset, screen):
    flags = [name for flag, name in DETAIL_STATES.items() if has(state, flag)]
    if not has(state, SENSITIVE) and not has(state, EDITABLE):
        flags.append("insensitive")
    point = window_origin = None
    with suppress(dbus.DBusException):
        left, top, width, height = extents(node, coord_type)
        x = offset[0] + left + width // 2
        y = offset[1] + top + height // 2
        if width > 0 and height > 0 and 0 <= x < screen[0] and 0 <= y < screen[1]:
            point = (x, y)
            if coord_type == SCREEN:
                lx, ly, _, _ = extents(node, WINDOW)
                window_origin = (left - lx, top - ly)
    value = ""
    if role in {"entry", "text", "table cell", "paragraph", "heading"}:
        with suppress(dbus.DBusException):
            length = prop(node, "Text.CharacterCount")
            limit = 512 if has(state, FOCUSED) else 100
            value = call(node, "Text.GetText", "ii", (0, min(length, limit))) or ""
    content = excerpt(name[:160], len(name))
    if value and (value != name or length > len(name)):
        content += f" value={excerpt(value, length)}"
    label = f"{role} {content} [{','.join(flags) or 'visible'}]"
    return label if point else label + " -", point, window_origin


def tree(root, relative, origin, screen, max_lines):
    coord_type = WINDOW if relative else SCREEN
    offset = origin if relative else (0, 0)
    rows = []
    pending = [(root, 0, "")]
    deadline = monotonic() + 0.58
    for _ in range(1200):
        if not pending or len(rows) == max_lines or monotonic() >= deadline:
            break
        node, depth, ancestor_name = pending.pop()
        if node is None:
            rows.append(("  " * depth + "… (children truncated)", None, None))
            continue
        with suppress(dbus.DBusException):
            state = call(node, "GetState")
            if rows and not has(state, SHOWING):
                continue
            role = call(node, "GetRoleName")
            name = prop(node, "Name") or ""
            repeated_label = role in {"label", "image", "icon"} and name == ancestor_name
            if not repeated_label and (not rows or name or role not in CONTAINERS):
                line, point, window_origin = describe(node, state, role, name, coord_type, offset, screen)
                rows.append(("  " * depth + line, point, window_origin))
                depth += 1
                ancestor_name = name
            # A closed menu can have hundreds of invisible descendants.
            if (role == "menu" and has(state, SELECTABLE)
                    and not (has(state, SELECTED) or has(state, EXPANDED))):
                continue
            if len(rows) < max_lines:
                # Sample large collections so nearby controls stay in the output.
                limit = COLLECTION_LIMITS.get(role, 48)
                descendants, truncated = children(node, limit, deadline)
                if truncated and role == "table" and has(state, EDITABLE) and monotonic() < deadline:
                    descendants.extend(first_cells(node, deadline))
                if truncated or (descendants and monotonic() >= deadline):
                    pending.append((None, depth, ""))
                pending.extend((child, depth, ancestor_name) for child in
                               reversed(descendants))

    if pending and max_lines > 1:
        rows = rows[:max_lines - 1] + [("… (tree limit reached)", None, None)]
    return rows


def main():
    pid, focused, x, y, width, height, limit = map(int, sys.argv[1:-1])
    global bus
    bus = connect()
    # A new dialog can take about a second to appear in the tree.
    deadline = monotonic() + 1.5
    while True:
        root, relative = find_window(pid, sys.argv[-1], focused, (x, y))
        if root is not None or monotonic() >= deadline:
            break
        sleep(.1)
    if root is None:
        print(json.dumps("No matching accessible window."))
    else:
        print(json.dumps(tree(root, relative, (x, y), (width, height), limit)))


if __name__ == "__main__":
    main()

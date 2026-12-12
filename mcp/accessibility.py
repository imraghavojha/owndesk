"""Read one bounded AT-SPI tree on the private desktop's bus."""

from contextlib import suppress
import json
import sys
from time import monotonic

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio, GLib

DBUS = "org.freedesktop.DBus"
AX = "org.a11y.atspi."
ROOT = "/org/a11y/atspi/accessible/root"
REGISTRY = (AX + "Registry", ROOT)


def connect():
    session = Gio.bus_get_sync(Gio.BusType.SESSION)
    address, = session.call_sync(
        "org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress",
        None, GLib.VariantType.new("(s)"), Gio.DBusCallFlags.NONE, 200, None,
    ).unpack()
    flags = Gio.DBusConnectionFlags
    return Gio.DBusConnection.new_for_address_sync(
        address, flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, None,
    )


def call(node, method, args=None, timeout=120):
    interface, _, name = method.rpartition(".")
    if not interface.startswith(DBUS):
        interface = AX + (interface or "Accessible")
    value, = bus.call_sync(*node, interface, name, args, None,
                           Gio.DBusCallFlags.NO_AUTO_START, timeout, None).unpack()
    return value


def prop(node, key, timeout=120):
    interface, _, name = key.rpartition(".")
    args = GLib.Variant("(ss)", (AX + (interface or "Accessible"), name))
    return call(node, DBUS + ".Properties.Get", args, timeout)


def children(node, limit, deadline=float("inf"), timeout=120):
    count = prop(node, "ChildCount", timeout)
    if not count:
        return [], False
    if count <= limit:
        with suppress(GLib.Error):
            return call(node, "GetChildren", timeout=timeout), False
    # A spreadsheet may expose millions of cells. Never fetch the whole collection.
    found = []
    for index in range(min(count, limit)):
        if monotonic() >= deadline:
            break
        with suppress(GLib.Error):
            child = call(node, "GetChildAtIndex", GLib.Variant("(i)", (index,)), timeout)
            if child[0]:
                found.append(child)
    return found, len(found) < count


def has(state, flag):
    word, bit = divmod(flag, 32)
    return word < len(state) and state[word] & (1 << bit)


def extents(node, coord_type):
    return call(node, "Component.GetExtents", GLib.Variant("(u)", (coord_type,)))


def find_window(pid, title, focused, origin):
    # Ask only the matching application. On Ubuntu 24.04, loading every
    # application's AT-SPI cache can crash Calc on a later read after import.
    for app in call(REGISTRY, "GetChildren")[:100]:
        with suppress(GLib.Error):
            args = GLib.Variant("(s)", (app[0],))
            if call((DBUS, "/org/freedesktop/DBus"), DBUS + ".GetConnectionUnixProcessID", args) != pid:
                continue
            # X11 can map a file chooser while GTK is still busy opening it.
            gtk = (prop(app, "Application.ToolkitName", 2000) or "").casefold() == "gtk"
            relative = gtk and (prop(app, "Application.Version") or "").startswith("4.")
            nodes, _ = children(app, 100, timeout=2000)
            windows = [node for node in nodes if has(call(node, "GetState"), Atspi.StateType.SHOWING)]
            titled = [node for node in windows if prop(node, "Name") == title]
            if len(titled) == 1:
                return titled[0], relative
            candidates = titled or windows
            if focused:
                active = [node for node in candidates if has(call(node, "GetState"), Atspi.StateType.ACTIVE)]
                if len(active) == 1:
                    return active[0], relative
            if not relative:
                matches = []
                for node in candidates:
                    with suppress(GLib.Error):
                        if extents(node, Atspi.CoordType.SCREEN)[:2] == origin:
                            matches.append(node)
                if len(matches) == 1:
                    return matches[0], relative
            break
    return None, False


DETAIL_STATES = (
    Atspi.StateType.ACTIVE, Atspi.StateType.FOCUSED, Atspi.StateType.EDITABLE,
    Atspi.StateType.CHECKED, Atspi.StateType.SELECTED, Atspi.StateType.EXPANDED,
    Atspi.StateType.COLLAPSED, Atspi.StateType.MODAL,
)
CONTAINERS = {"animation", "filler", "icon", "image", "label", "panel", "scroll pane",
              "section", "separator", "split pane", "table cell", "unknown", "viewport"}
COLLECTION_LIMITS = {"list": 8, "list box": 8, "table": 24, "tree table": 24}


def describe(node, state, role, name, coord_type, offset, screen):
    flags = [flag.value_nick for flag in DETAIL_STATES if has(state, flag)]
    if not has(state, Atspi.StateType.SENSITIVE) and not has(state, Atspi.StateType.EDITABLE):
        flags.append("insensitive")
    point = window_origin = None
    with suppress(GLib.Error):
        left, top, width, height = extents(node, coord_type)
        x = offset[0] + left + width // 2
        y = offset[1] + top + height // 2
        if width > 0 and height > 0 and 0 <= x < screen[0] and 0 <= y < screen[1]:
            point = (x, y)
            if coord_type == Atspi.CoordType.SCREEN:
                lx, ly, _, _ = extents(node, Atspi.CoordType.WINDOW)
                window_origin = (left - lx, top - ly)
    value = ""
    if role in {"text", "table cell", "paragraph", "heading"}:
        with suppress(GLib.Error):
            length = min(prop(node, "Text.CharacterCount"), 100)
            value = call(node, "Text.GetText", GLib.Variant("(ii)", (0, length))) or ""
    content = json.dumps(name[:160], ensure_ascii=False) if name else '""'
    if value and value != name:
        content += f" value={json.dumps(value, ensure_ascii=False)}"
    label = f"{role} {content} [{','.join(flags) or 'visible'}]"
    return label if point else label + " -", point, window_origin


def tree(root, relative, origin, screen, max_lines):
    coord_type = Atspi.CoordType.WINDOW if relative else Atspi.CoordType.SCREEN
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
        with suppress(GLib.Error):
            state = call(node, "GetState")
            if rows and not has(state, Atspi.StateType.SHOWING):
                continue
            role = call(node, "GetRoleName")
            name = prop(node, "Name") or ""
            repeated_label = role in {"label", "image", "icon"} and name == ancestor_name
            if not repeated_label and (not rows or name or role not in CONTAINERS):
                line, point, window_origin = describe(node, state, role, name, coord_type, offset, screen)
                rows.append(("  " * depth + line, point, window_origin))
                depth += 1
                ancestor_name = name
            if len(rows) < max_lines:
                # Sample large collections so nearby controls stay in the output.
                limit = COLLECTION_LIMITS.get(role, 48)
                descendants, truncated = children(node, limit, deadline)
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
    root, relative = find_window(pid, sys.argv[-1], focused, (x, y))
    if root is None:
        print(json.dumps("No matching accessible window."))
    else:
        print(json.dumps(tree(root, relative, (x, y), (width, height), limit)))


if __name__ == "__main__":
    main()

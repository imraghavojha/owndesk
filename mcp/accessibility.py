"""Read the private desktop's AT-SPI registry in a bounded subprocess."""

from contextlib import suppress
import json
import os
import sys
from time import monotonic

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio, GLib


def connect():
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    address, = bus.call_sync(
        "org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress",
        None, GLib.VariantType.new("(s)"), Gio.DBusCallFlags.NONE, 200, None,
    ).unpack()
    os.environ["AT_SPI_BUS_ADDRESS"] = address
    Atspi.set_timeout(120, 120)
    Atspi.init()
    return Atspi.get_desktop(0)


def children(node, count, deadline=float("inf")):
    for index in range(count):
        if monotonic() >= deadline:
            break
        with suppress(GLib.Error):
            child = node.get_child_at_index(index)
            if child is not None:
                yield child


def find_window(desktop, pid, title, focused, origin):
    for app in children(desktop, min(desktop.get_child_count(), 100)):
        with suppress(GLib.Error):
            if app.get_process_id() != pid:
                continue
            # X11 can map a file chooser while GTK is still busy opening it.
            Atspi.set_timeout(2000, 2000)
            # GTK 4 on X11 reports (0, 0) for screen coordinates. Its
            # window-relative coordinates can be translated using X11.
            relative = ((app.get_toolkit_name() or "").casefold() == "gtk"
                        and (app.get_toolkit_version() or "").startswith("4."))
            windows = [node for node in children(app, min(app.get_child_count(), 100)) if showing(node)]
            # A dialog's accessible name can differ from its X11 title.
            titled = [node for node in windows if node.get_name() == title]
            if len(titled) == 1:
                return titled[0], relative
            # Without a title match, only the active window or one at the same place will do.
            candidates = titled or windows
            if focused:
                active = [node for node in candidates
                          if node.get_state_set().contains(Atspi.StateType.ACTIVE)]
                if len(active) == 1:
                    return active[0], relative
            if not relative:
                matches = []
                for node in candidates:
                    component = node.get_component_iface()
                    if component is not None:
                        bounds = component.get_extents(Atspi.CoordType.SCREEN)
                        if (bounds.x, bounds.y) == origin:
                            matches.append(node)
                if len(matches) == 1:
                    return matches[0], relative
            break
    return None, False


def showing(node):
    return node.get_state_set().contains(Atspi.StateType.SHOWING)


DETAIL_STATES = (
    Atspi.StateType.ACTIVE, Atspi.StateType.FOCUSED, Atspi.StateType.EDITABLE,
    Atspi.StateType.CHECKED, Atspi.StateType.SELECTED, Atspi.StateType.EXPANDED,
    Atspi.StateType.COLLAPSED, Atspi.StateType.MODAL,
)
CONTAINERS = {"animation", "filler", "icon", "image", "label", "panel", "scroll pane",
              "section", "separator", "split pane", "table cell", "unknown", "viewport"}
COLLECTION_LIMITS = {"list": 8, "list box": 8, "table": 24, "tree table": 24}


def describe(node, state, role, name, coord_type, offset, screen):
    flags = [flag.value_nick for flag in DETAIL_STATES if state.contains(flag)]
    if not state.contains(Atspi.StateType.SENSITIVE) and not state.contains(Atspi.StateType.EDITABLE):
        flags.append("insensitive")
    component = node.get_component_iface()
    point = window_origin = None
    if component is not None:
        bounds = component.get_extents(coord_type)
        x = offset[0] + bounds.x + bounds.width // 2
        y = offset[1] + bounds.y + bounds.height // 2
        if bounds.width > 0 and bounds.height > 0 and 0 <= x < screen[0] and 0 <= y < screen[1]:
            point = (x, y)
            if coord_type == Atspi.CoordType.SCREEN:
                with suppress(GLib.Error):
                    local = component.get_extents(Atspi.CoordType.WINDOW)
                    window_origin = (bounds.x - local.x, bounds.y - local.y)
    value = ""
    if role in {"text", "table cell", "paragraph", "heading"}:
        with suppress(GLib.Error):
            text = node.get_text_iface()
            if text is not None:
                value = Atspi.Text.get_text(text, 0, min(text.get_character_count(), 100)) or ""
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
            state = node.get_state_set()
            if rows and not state.contains(Atspi.StateType.SHOWING):
                continue
            role = node.get_role_name()
            name = node.get_name() or ""
            repeated_label = role in {"label", "image", "icon"} and name == ancestor_name
            if not repeated_label and (not rows or name or role not in CONTAINERS):
                line, point, window_origin = describe(node, state, role, name, coord_type, offset, screen)
                rows.append(("  " * depth + line, point, window_origin))
                depth += 1
                ancestor_name = name
            if len(rows) < max_lines:
                # Sample large collections so nearby controls stay in the output.
                limit = COLLECTION_LIMITS.get(role, 48)
                count = node.get_child_count()
                descendants = list(children(node, min(count, limit), deadline))
                if count > limit or (count and monotonic() >= deadline):
                    pending.append((None, depth, ""))
                pending.extend((child, depth, ancestor_name) for child in
                               reversed(descendants))

    if pending and max_lines > 1:
        rows = rows[:max_lines - 1] + [("… (tree limit reached)", None, None)]
    return rows


def main():
    pid, focused, x, y, width, height, limit = map(int, sys.argv[1:-1])
    desktop=connect()
    if limit == 241:
        print(json.dumps("opened"))
        return
    root, relative = find_window(desktop, pid, sys.argv[-1], focused, (x, y))
    if limit == 242:
        print(json.dumps("opened"))
        return
    if root is None:
        print(json.dumps("No matching accessible window."))
    else:
        Atspi.set_timeout(120, 120)
        print(json.dumps(tree(root, relative, (x, y), (width, height), limit)))


if __name__ == "__main__":
    if len(sys.argv)>1:
        main()
        if sys.argv[-2] == "243":
            Atspi.exit()
    else:
        for command in sys.stdin:
            sys.argv=[sys.argv[0],*json.loads(command)]
            main()
            sys.stdout.flush()

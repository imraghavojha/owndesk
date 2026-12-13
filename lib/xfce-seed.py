"""Seed new XFCE settings from installed defaults before the session starts."""
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import xml.etree.ElementTree as ET

CHANNELS = Path("xfce4/xfconf/xfce-perchannel-xml")


def publish(tree, target):
    # Link once, without replacing a user's settings.
    with NamedTemporaryFile(dir=target.parent) as staged:
        tree.write(staged, encoding="UTF-8", xml_declaration=True)
        staged.flush()
        os.link(staged.name, target)


def shortcuts(target, roots):
    # libxfce4ui clones the default branch into custom, one D-Bus call per
    # shortcut. Handle only the stock layout. Leave local and layered sets alone.
    files = [Path(root) / CHANNELS / target.name for root in roots]
    files = [file for file in files if file.is_file()]
    if len(files) != 1 or os.path.lexists(target):
        return
    tree = ET.parse(files[0])
    channel = tree.getroot()
    if (channel.get("name") != "xfce4-keyboard-shortcuts"
            or sorted(p.get("name", "") for p in channel) != ["commands", "xfwm4"]
            or any("locked" in p.attrib or "unlocked" in p.attrib for p in tree.iter())):
        return
    for group in channel:
        if len(group) != 1 or group[0].get("name") != "default" or not len(group[0]):
            return
        group[0].set("name", "custom")
        ET.SubElement(group[0], "property", name="override", type="bool", value="true")
    publish(tree, target)


# xfwm4 4.18 settings.c connects its property-changed handler before loading
# the defaults. Seed only known settings with their actual xfconf types.
# Some values that look like booleans (e.g. title_shadow_active) are strings.
TYPES = {
    "string": {
        "activate_action", "button_layout", "double_click_action", "easy_click", "placement_mode", "theme",
        "title_alignment", "title_font", "title_shadow_active", "title_shadow_inactive", "vblank_mode",
    },
    "bool": {
        "borderless_maximize", "box_move", "box_resize", "click_to_focus", "cycle_apps_only",
        "cycle_draw_frame", "cycle_hidden", "cycle_minimized", "cycle_minimum", "cycle_preview",
        "cycle_raise", "cycle_workspaces", "focus_hint", "focus_new", "full_width_title",
        "horiz_scroll_opacity", "mousewheel_rollup", "prevent_focus_stealing", "raise_on_click",
        "raise_on_focus", "raise_with_any_button", "repeat_urgent_blink", "scroll_workspaces",
        "show_app_icon", "show_dock_shadow", "show_frame_shadow", "show_popup_shadow", "snap_resist",
        "snap_to_border", "snap_to_windows", "tile_on_move", "titleless_maximize", "toggle_workspaces",
        "unredirect_overlays", "urgent_blink", "use_compositing", "wrap_cycle", "wrap_layout",
        "wrap_windows", "wrap_workspaces", "zoom_desktop", "zoom_pointer",
    },
    "int": {
        "button_offset", "button_spacing", "cycle_tabwin_mode", "double_click_distance", "double_click_time",
        "focus_delay", "frame_border_top", "frame_opacity", "inactive_opacity", "maximized_offset",
        "move_opacity", "placement_ratio", "popup_opacity", "raise_delay", "resize_opacity",
        "shadow_delta_height", "shadow_delta_width", "shadow_delta_x", "shadow_delta_y", "shadow_opacity",
        "snap_width", "title_horizontal_offset", "title_vertical_offset_active",
        "title_vertical_offset_inactive", "workspace_count", "wrap_resistance",
    },
}


def seed(template, target, defaults, roots=()):
    tree = ET.parse(template)
    general = tree.find("property[@name='general']")
    # Both the session defaults and distributor settings precede xfwm4's
    # built-in values. Leave every property already supplied by either alone.
    supplied = {p.get("name") for p in general}
    for root in roots:
        channel = Path(root) / CHANNELS / "xfwm4.xml"
        if channel.is_file():
            supplied.update(p.get("name") for p in ET.parse(channel).findall("property[@name='general']/property"))
    for line in defaults.read_text().splitlines():
        name, _, value = line.partition("=")
        for kind, names in TYPES.items():
            if name in names and name not in supplied and value:
                ET.SubElement(general, "property", name=name, type=kind, value=value)
                supplied.add(name)
    publish(tree, target)


if __name__ == "__main__":
    target = Path(sys.argv[1])
    roots = os.environ["XDG_CONFIG_DIRS"].split(":")
    # Let xfwm4 handle any existing local rc file.
    if not (Path(os.environ["XDG_CONFIG_HOME"]) / "xfce4/xfwm4/xfwm4rc").exists():
        seed(Path(__file__).resolve().parents[1] / "config/xfce/xfwm4.xml", target / "xfwm4.xml",
             Path("/usr/share/xfwm4/defaults"), roots)
    shortcuts(target / "xfce4-keyboard-shortcuts.xml", roots)

"""Initialize only the xfwm4 defaults whose first write reloads the whole theme."""
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import xml.etree.ElementTree as ET

# xfwm4 4.18 settings.c connects its property-changed handler before loading
# the defaults. Each of these properties calls reloadScreenSettings again.
TYPES = {
    "string": {"theme", "button_layout", "title_alignment", "title_font", "double_click_action", "easy_click"},
    "int": {"frame_opacity", "inactive_opacity", "popup_opacity"},
    "bool": {"borderless_maximize", "titleless_maximize", "show_dock_shadow", "show_frame_shadow", "show_popup_shadow"},
}


def seed(template, target, defaults, roots=()):
    tree = ET.parse(template)
    general = tree.find("property[@name='general']")
    # Both the session defaults and distributor settings precede xfwm4's
    # built-in values. Leave every property already supplied by either alone.
    supplied = {p.get("name") for p in general}
    for root in roots:
        channel = Path(root) / "xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml"
        if channel.is_file():
            supplied.update(p.get("name") for p in ET.parse(channel).findall("property[@name='general']/property"))
    for line in defaults.read_text().splitlines():
        name, _, value = line.partition("=")
        for kind, names in TYPES.items():
            if name in names and name not in supplied and value:
                ET.SubElement(general, "property", name=name, type=kind, value=value)
                supplied.add(name)
    # Publish once, without replacing a user's settings.
    with NamedTemporaryFile(dir=target.parent) as staged:
        tree.write(staged, encoding="UTF-8", xml_declaration=True)
        staged.flush()
        os.link(staged.name, target)


if __name__ == "__main__":
    # Let xfwm4 handle any existing local rc file.
    if not (Path(os.environ["XDG_CONFIG_HOME"]) / "xfce4/xfwm4/xfwm4rc").exists():
        seed(Path(__file__).resolve().parents[1] / "config/xfce/xfwm4.xml", Path(sys.argv[1]),
             Path("/usr/share/xfwm4/defaults"), os.environ["XDG_CONFIG_DIRS"].split(":"))

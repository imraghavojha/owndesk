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


def seed(template, target, defaults):
    general_file = ET.parse(template)
    general = general_file.find("property[@name='general']")
    for line in defaults.read_text().splitlines():
        name, _, value = line.partition("=")
        for kind, names in TYPES.items():
            if name in names and value:
                ET.SubElement(general, "property", name=name, type=kind, value=value)
    # Publish once, without replacing a user's settings.
    with NamedTemporaryFile(dir=target.parent) as staged:
        general_file.write(staged, encoding="UTF-8", xml_declaration=True)
        staged.flush()
        os.link(staged.name, target)


if __name__ == "__main__":
    # A local rc file or a distributor channel overrides the shipped defaults.
    # In either case leave the ordinary template and let xfwm4 do the merging.
    target = Path(sys.argv[1])
    channel = "xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml"
    roots = os.environ["XDG_CONFIG_DIRS"].split(":")
    if (not (Path(os.environ["XDG_CONFIG_HOME"]) / "xfce4/xfwm4/xfwm4rc").exists()
            and not any((Path(root) / channel).exists() for root in roots)):
        seed(Path(__file__).resolve().parents[1] / "config/xfce/xfwm4.xml", target, Path("/usr/share/xfwm4/defaults"))

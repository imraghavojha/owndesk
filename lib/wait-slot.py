"""Wake a queued CLI when systemd removes a RuntimeDirectory. The allocator rechecks under lock."""
from pathlib import Path
import sys

from gi.repository import Gio, GLib

root = Path(sys.argv[1])
delay = int(sys.argv[2]) * 1000
occupied = {"agent-desktop-" + token for token in sys.argv[3:]}
loop = GLib.MainLoop()


def changed(_monitor, file, _other, event):
    if event == Gio.FileMonitorEvent.DELETED and file.get_basename() in occupied:
        loop.quit()


# Watch before checking so a stop between listing the units and waiting cannot be missed.
try:
    monitor = Gio.File.new_for_path(str(root)).monitor_directory(Gio.FileMonitorFlags.NONE, None)
except GLib.Error:
    pass  # Still poll for released clients and lease expiry at the normal interval.
else:
    monitor.connect("changed", changed)
    if any(not (root / name).is_dir() for name in occupied):
        # A stopped unit or a queued start that has no runtime directory yet.
        delay = min(delay, 200)
GLib.timeout_add(delay, loop.quit)
loop.run()

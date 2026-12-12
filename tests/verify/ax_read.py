"""Return only control availability in the assigned private AT-SPI registry."""
import json
from pathlib import Path
import sys
import time
from collections import deque
sys.path.insert(0, str(Path(sys.argv[1]) / "mcp"))
from accessibility import Atspi, GLib, connect, children

desktop = connect()
Atspi.set_timeout(250,250)
deadline = time.monotonic()+6
pending=deque((node,False) for node in children(desktop,desktop.get_child_count(),deadline))
labels = {"Instructions": False,"Save draft": False,"Dispatch": False}
seen=docs=0
while pending and seen<1650 and time.monotonic()<deadline:
    node,doc=pending.popleft()
    seen+=1
    try:
        role=node.get_role_name()
        if role in ("document web","document frame"):
            doc=True
            docs+=1
        name=node.get_name()
        if name in labels and doc:
            labels[name]=True
        if all(labels.values()):
            break
        for child in children(node,min(node.get_child_count(),120),deadline):
            pending.append((child,doc))
    except GLib.Error:
        pass
print(json.dumps(dict(seen=seen, docs=docs, notes=labels["Instructions"],save=labels["Save draft"],
                      title=labels["Dispatch"], deadline=time.monotonic()>=deadline)))

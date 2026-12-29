"""Run real workspace-write and read-only clients against a fixed loopback provider."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

import replay

hook=Path(__file__).with_name("agent-shell.sh").resolve()
assert hashlib.sha256(hook.read_bytes()).hexdigest()==replay.HOOK_SHA256
assert sys.argv[1] in {"own","t3base"}
with tempfile.TemporaryDirectory(dir=Path.home()) as tmp:
    for i in range(4):
        for task in (["coding","analysis"] if i%2==0 else ["analysis","coding"]):
            for n in ([1,2,4] if i%2==0 else [4,2,1]):
                args=SimpleNamespace(task=task,agents=n,fresh=True,full_access=False)
                for profile in (["t3os","shell"] if i%2==0 else ["shell","t3os"]):
                    folder=Path(tmp)/f"{task}-{i}-{n}-{profile}"
                    result=replay.cohort(folder,hook,profile,2_000+i*20+n,args)
                    calls=[c for s in result["sessions"] for c in s["calls"]]
                    assert len(calls)==12*n and all(c["ok"] for c in calls)
                    result.update(guest=sys.argv[1],trial=i,verified=len(calls))
                    print(json.dumps(result),flush=True)

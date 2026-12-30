"""Compare serial and grouped calls on the booted OS with its installed client and instructions."""
import json, shutil, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
import trial

hook=Path("/usr/local/lib/t3os/agent-shell.sh")
if "--own" in sys.argv:
    assert not hook.exists()
else:
    assert trial.replay.hashlib.sha256(hook.read_bytes()).hexdigest()==trial.replay.HOOK_SHA256
for r in range(4):
    for task in (["coding","analysis"] if r%2==0 else ["analysis","coding"]):
        for n in ([1,4] if r%2==0 else [4,1]):
            for group in ([False,True] if r in (0,3) else [True,False]):
                with tempfile.TemporaryDirectory(dir=Path.home()) as d:
                    if "--warm" in sys.argv:
                        notice=Path(".cache/t3os/notice.json")
                        (Path(d)/notice).parent.mkdir(parents=True)
                        shutil.copyfile(Path.home()/notice,Path(d)/notice)
                    args=SimpleNamespace(task=task,agents=n,profile="shell",seed=4000+50*r+n,
                              group=group,sandbox="workspace-write" if task=="coding" else "read-only")
                    result=trial.cohort(Path(d),hook,args)
                    calls=[c for turn in result["turns"] for client in turn["sessions"] for c in client["calls"]]
                    assert all(c["ok"] for c in calls)
                    assert len(calls)==n*(3 if group else 12)
                    result.update(verified=12*n,trial=r)
                    print(json.dumps(result),flush=True)

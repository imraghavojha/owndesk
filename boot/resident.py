"""Count persistent workers inside the same app server, before and after actual MCP calls."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import json, os, shutil, subprocess, sys, tempfile, threading, time

import trial

source = Path(sys.argv[1]).resolve()
assert sha256(source.read_bytes()).hexdigest()=="518d3c341c4ca380916f0f73d0eb2d3fadfa00248db34ce88cea2e42d097fab0"
app = trial.replay.CODEX
regular = trial.replay.request_item


def request(index,code,profile,task):
    if code=="probe":
        # Upstream wait(0) does not allocate a display.
        return dict(type="function_call",call_id=f"call_{index}",namespace="mcp__desktop",name="wait",
                    arguments=json.dumps(dict(seconds=0)))
    return regular(index,code,profile,task)


trial.replay.request_item=request


def memory():
    pss = anon = servers = mcp_kib = 0
    for pid in (trial.scope/"cgroup.procs").read_text().splitlines():
        if pid==str(os.getpid()):
            continue
        proc=Path("/proc")/pid
        try:
            cmd=(proc/"cmdline").read_bytes()
            lines=(proc/"smaps_rollup").read_text().splitlines()
        except (FileNotFoundError,ProcessLookupError,PermissionError):
            continue
        kb={line.split()[0]:int(line.split()[1]) for line in lines if line.startswith(("Pss:","Pss_Anon:"))}
        pss+=kb["Pss:"]
        anon+=kb["Pss_Anon:"]
        if b"desktop_mcp" in cmd:
            servers+=1
            mcp_kib+=kb["Pss:"]
    assert pss>2048
    return dict(pss_kib=pss,anon_kib=anon,workers=servers,mcp_kib=mcp_kib)


def run(folder,variant,count,trip):
    env=dict(HOME=str(folder),CODEX_HOME=str(folder/".codex"),USER=os.environ["USER"],
             SHELL="/bin/bash",PATH="/usr/local/bin:/usr/bin:/bin",LANG="C.UTF-8")
    (folder/".codex").mkdir()
    notice=Path(".cache/t3os/notice.json")
    if (Path.home()/notice).is_file():
        (folder/notice).parent.mkdir(parents=True)
        shutil.copyfile(Path.home()/notice,folder/notice)
    cmd=[app,"app-server","--listen","stdio://"]
    for feature in ("apps","plugins","browser_use","image_generation"):
        cmd+=["--disable",feature]
    if variant in {"eager","forced"}:
        cmd+=["--disable","mcp_connection_sharing","--disable","mcp_lazy_stdio_startup"]
    if variant!="shell":
        args=[str(source)]
        if variant=="isolated":
            args=["-IS",str(source)]
        if variant=="compiled":
            # Let the interpreter check the source and invalidate old bytecode.
            args=["-IS","-c","import sys; sys.path.insert(0,sys.argv[1]); import desktop_mcp; desktop_mcp.serve()",str(cached)]
        (folder/".codex/config.toml").write_text(
            '[mcp_servers.desktop]\ncommand = "/usr/bin/python3"\nargs = '+json.dumps(args)+
            '\ndefault_tools_approval_mode = "approve"\n')
    with ExitStack() as stack:
        cases=[]
        for i in range(count):
            root=folder/f"client{i}"
            root.mkdir()
            server=stack.enter_context(trial.HTTPServer(("127.0.0.1",0),trial.replay.Replay))
            opts=SimpleNamespace(task="coding",sandbox="workspace-write",profile="shell")
            params=trial.prepare(server,root,None,1900+trip*40+i,opts)
            if variant in {"project","sequence","forced"}:
                params["cwd"]=str(folder/"client0")
                (folder/"client0"/f"identity{i}").write_text(str(i))
            else:
                (root/f"identity{i}").write_text(str(i))
            thread=threading.Thread(target=server.serve_forever,args=(.02,),daemon=True)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            cases.append((server,params))
        start=time.monotonic()
        with subprocess.Popen(cmd,cwd=folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=env,text=True,bufsize=1) as p:
            trial.request(p,"initialize",dict(clientInfo=dict(name="bench",version="1")),0)
            trial.wait(p,1)
            trial.request(p,"initialized",{})
            opened={}
            primed=variant in {"sequence","stagger","forced"}
            for i,(_,params) in enumerate(cases,1):
                trial.request(p,"thread/start",params,i)
                if i==1 and primed:
                    opened.update(trial.wait(p,1))
                    first=cases[0][0]
                    first.offset=10
                    first.steps=[("identity","cat identity0","0")]
                    trial.request(p,"turn/start",dict(threadId=opened[1]["thread"]["id"],
                                  input=[dict(type="text",text="prime")]),1001)
                    trial.wait(p,1,turns=True)
                    assert len(first.calls)==1 and first.calls[0]["ok"]
            if len(opened)<count:
                opened.update(trial.wait(p,count-len(opened)))
            ids=[opened[i]["thread"]["id"] for i in range(1,count+1)]
            assert len(set(ids))==count
            setup=trial.ms(time.monotonic()-start)
            phases=[]
            for r,label in enumerate(("first","again","tool","resume")):
                probe=r==2 and variant!="shell"
                for i,(server,_) in enumerate(cases):
                    server.calls=[]
                    server.index=0
                    server.offset=r*2
                    server.steps=[("wake","probe","ok")] if probe else [("identity",f"cat identity{i}",str(i))]
                before=time.monotonic()
                for i,tid in enumerate(ids,1):
                    trial.request(p,"turn/start",dict(threadId=tid,input=[dict(type="text",text=label)]),100*(r+1)+i)
                trial.wait(p,count,turns=True)
                elapsed=trial.ms(time.monotonic()-before)
                assert all(len(s.calls)==1 and s.calls[0]["ok"] for s,_ in cases)
                time.sleep(.25)
                phases.append(dict(phase=label,wall_ms=elapsed,**memory()))
            p.stdin.close()
            p.wait(timeout=20)
    print(json.dumps(dict(profile=variant,sessions=count,trial=trip,setup_ms=setup,phases=phases,
                          verified=4*count+int(primed))),flush=True)


with tempfile.TemporaryDirectory(dir=Path.home()) as temp:
    cached=Path(temp)
    shutil.copyfile(source,cached/"desktop_mcp.py")
    subprocess.run(["/usr/bin/python3","-IS","-m","py_compile",cached/"desktop_mcp.py"],check=True)
    modes=["shell","stock","isolated","compiled","eager"]
    samples=[1,12]
    if sys.argv[2:]==["--projects"]:
        modes=["stock","project","stagger","sequence","forced"]
        samples=[12]
    elif len(sys.argv)>2:
        modes=sys.argv[2:]
        samples=[4]
    for trip in range(1 if samples==[4] else len(modes)):
        for count in (samples if trip%2==0 else reversed(samples)):
            for variant in modes[trip:]+modes[:trip]:
                with tempfile.TemporaryDirectory(dir=Path.home()) as home:
                    run(Path(home),variant,count,trip)

"""Measure Codex's internal Git work and real tool replies on private local clones."""
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
import hashlib, itertools, json, os, shutil, subprocess as sp, sys, tempfile, threading, time
import trial

sample=Path(sys.argv[1]).resolve()
hook=Path(os.environ["T3"])/"stick/root/usr/local/lib/t3os/agent-shell.sh"
assert hashlib.sha256(hook.read_bytes()).hexdigest()==trial.replay.HOOK_SHA256
git=shutil.which("git")
assert len(sp.check_output([git,"ls-files"],cwd=sample).splitlines())==41725
config=["-c","core.fsmonitor=false","-c","core.untrackedCache=false"]
status=["status","--porcelain","--untracked-files=all"]
readme=(sample/"README.md").read_text()
project=json.loads((sample/"package.json").read_text())
warm=os.environ.get("STUDY")=="warm"
modes=["stock","normal","all"] if warm else ["stock","cache","both"]
clock=time.monotonic


def probe(g,path):
    # Check the default display of an untracked directory after removal of its last file.
    leaf=path/"scratch"/"nested"/"empty"/"last.md"
    leaf.parent.mkdir(parents=True)
    leaf.write_text("content")
    time.sleep(1.1)
    assert g(path,"status","--porcelain")==g(path,"--no-optional-locks",*config,"status","--porcelain")
    leaf.unlink()
    cmd=["--no-optional-locks","-c","core.fsmonitor=false","status","--porcelain=v2",
         "--branch","--no-ahead-behind","--ignore-submodules=dirty"]
    expected=g(path,"-c","core.untrackedCache=false",*cmd)
    assert "scratch" not in expected
    observed=g(path,*cmd)
    normal=g(path,"status","--porcelain")
    assert "scratch" not in g(path,*status)
    return dict(native_match=expected==observed,normal_match="scratch" not in normal)


def run(folder,n,t,mode,repeats):
    env=dict(HOME=str(folder),CODEX_HOME=str(folder/".codex"),GIT_CONFIG_NOSYSTEM="1",
             SHELL="/bin/bash",USER=os.environ["USER"],LANG="C.UTF-8",PATH=os.environ["PATH"])
    (folder/".codex").mkdir()
    def g(path,*args):
        return sp.check_output([git,*args],cwd=path,env=env,stdin=sp.DEVNULL,timeout=150).decode()
    # Include startup and preparation costs for the caches but exclude the common checkout.
    paths=[folder/f"checkout{i}" for i in range(n)]
    for path in paths:
        g(folder,"clone","--quiet","--no-tags","--shared",sample,path)
        (path/".git/info").mkdir(exist_ok=True)
        with (path/".git/info/exclude").open("a") as exclude:
            exclude.write("\n/.git-error.log\n")
        assert g(path,*status)==""
    with ExitStack() as stack:
        cases=[]
        for i,path in enumerate(paths):
            server=stack.enter_context(trial.HTTPServer(("127.0.0.1",0),trial.replay.Replay))
            opts=SimpleNamespace(task="coding",sandbox="workspace-write",profile="t3os")
            scratch=folder/f"fixture{i}"
            scratch.mkdir()
            params=trial.prepare(server,scratch,hook,7400+10*t+i,opts)
            params["cwd"]=str(path)
            worker=threading.Thread(target=server.serve_forever,args=(.02,),daemon=True)
            worker.start()
            stack.callback(worker.join)
            stack.callback(server.shutdown)
            cases.append((server,params))
        initial_index=sum((p/".git/index").stat().st_size for p in paths)
        initial=trial.sample()[0]
        before=clock()
        for path in paths:
            if mode!="stock":
                g(path,"config","core.untrackedCache","true")
            if mode=="all":
                g(path,"config","status.showUntrackedFiles","all")
            if mode=="both":
                g(path,"config","core.fsmonitor","true")
                g(path,"fsmonitor--daemon","start")
                stack.callback(g,path,"fsmonitor--daemon","stop")
            if mode!="stock":
                assert (g(path,"status","--porcelain") if warm else g(path,*status))==""
            if mode=="both":
                g(path,"fsmonitor--daemon","status")
        prep=clock()-before
        index_growth=sum((p/".git/index").stat().st_size for p in paths)-initial_index
        launch=[trial.replay.CODEX,"app-server","--listen","stdio://"]
        for feature in ("apps","plugins","browser_use","image_generation","mcp_connection_sharing"):
            launch.extend(["--disable",feature])
        trace=folder/"trace"
        if t<0:
            env["GIT_TRACE2_EVENT"]=str(trace)
        with sp.Popen(launch,cwd=folder,env=env,stdin=sp.PIPE,stdout=sp.PIPE,text=True,bufsize=1) as p:
            trial.request(p,"initialize",dict(clientInfo=dict(name="bench",version="1")),0)
            trial.wait(p,1)
            trial.request(p,"initialized",{})
            for i,(_,params) in enumerate(cases,1):
                trial.request(p,"thread/start",params,i)
            opened=trial.wait(p,n)
            ids=[opened[i]["thread"]["id"] for i in range(1,n+1)]
            assert len(set(ids))==n
            timings=[]
            warnings=0
            for r in range(repeats):
                for i,(server,_) in enumerate(cases):
                    note=f"Note {r} in workspace {i}"
                    content=f"draft-{i}.md"
                    # Four turns without explicit Git commands, then a status check and cleanup.
                    steps=[
                        ("guide","head -n 6 README.md","\n".join(readme.splitlines()[:6]).strip()),
                        ("metadata",'''python3 -c 'import json;print(json.load(open("package.json"))["name"])' ''',project["name"]),
                        ("edit",f"echo '{note}' >> README.md && echo '{note}' > {content} && tail -n1 README.md",note),
                        ("rename",f"mv {content} review-{i}.md && cat review-{i}.md",f"Note {r-1} in workspace {i}"),
                        ("status","git status --porcelain --untracked-files=all 2> .git-error.log",f"M README.md\n?? review-{i}.md"),
                        ("remove",f"rm review-{i}.md && tail -n1 README.md",f"Note {r-3} in workspace {i}"),
                    ]
                    server.calls=[]
                    server.index=0
                    server.offset=3*r
                    server.steps=[steps[r%6]]
                cpu=trial.sample()[0]
                start=clock()
                for k,tid in enumerate(ids,1):
                    trial.request(p,"turn/start",dict(threadId=tid,input=[dict(type="text",text=f"Step {r}")]),1000+10*r+k)
                trial.wait(p,n,turns=True)
                elapsed=clock()-start
                used=trial.sample()[0]-cpu
                calls=[s.calls for s,_ in cases]
                assert all(len(c)==1 and c[0]["ok"] for c in calls)
                if r%6==4:
                    for path in paths:
                        log=path/".git-error.log"
                        for line in log.read_text().splitlines():
                            if mode!="both" or "fsmonitor_ipc__send_query" not in line:
                                raise AssertionError(line)
                            warnings+=1
                        log.unlink()
                timings.append(dict(turn=r,wall_ms=trial.ms(elapsed),cpu_ms=trial.ms(used),calls_ms=[c[0]["ms"] for c in calls]))
            p.stdin.close()
            p.wait(timeout=30)
        total_cpu=trial.sample()[0]-initial
        elapsed=clock()-before
        traces=[]
        if trace.exists():
            for line in trace.read_text().splitlines():
                event=json.loads(line)
                if event["event"]=="start" and "status" in event["argv"]:
                    traces.append(event["argv"])
        for i,path in enumerate(paths):
            expected=readme+"".join(f"Note {r} in workspace {i}\n" for r in range(2,repeats,6))
            assert (path/"README.md").read_text()==expected
            assert g(path,*status)==g(path,*config,*status)==" M README.md\n"
            if mode=="both":
                g(path,"fsmonitor--daemon","status")
        print(json.dumps(dict(agents=n,mode=mode,trial=t,trace_status=len(traces) if t<0 else None,
                     monitors_disabled=sum("core.fsmonitor=false" in args for args in traces) if t<0 else None,
                     index_growth=index_growth,probe=probe(g,paths[0]) if warm and t<0 else None,
                     verified=n*repeats,ipc_errors=warnings,prep_s=round(prep,5),total_s=round(elapsed,5),cpu_s=round(total_cpu,5),
                     timings=timings)),flush=True)


if len(sys.argv)>2:
    plan=[(1,-1,sys.argv[2])]
    turns=6
else:
    plan=[(1,-1,k) for k in modes]
    for t,order in enumerate(itertools.permutations(modes)):
        for n in ([1,4] if t%2==0 else [4,1]):
            plan.extend((n,t,k) for k in order)
    turns=18
for n,t,k in plan:
    with tempfile.TemporaryDirectory(dir=Path.home()) as home:
        run(Path(home),n,t,k,turns)

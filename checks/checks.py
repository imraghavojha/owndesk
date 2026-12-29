"""Verify native parallel tool requests and a single agent-check invocation with real test modules."""
from pathlib import Path
import sys, os, shutil, subprocess, json, tempfile, threading, re, time, shlex, statistics
from http.server import HTTPServer
sys.path.insert(0,str(Path("bench/agents").resolve()))
import replay
import verify
clock=replay.clock
ms=replay.ms
cases=["pallets__flask-5014","pytest-dev__pytest-10051","django__django-16819","django__django-16901"]
checker=Path("bin/agent-check").resolve()
folder=Path(__file__).resolve().parent/"comparisons"
hook=Path(os.environ["T3"])/"stick/root/usr/local/lib/t3os/agent-shell.sh"
assert replay.hashlib.sha256(hook.read_bytes()).hexdigest()==replay.HOOK_SHA256
stats=Path("/sys/fs/cgroup"+Path("/proc/self/cgroup").read_text().strip()[3:])

def setup():
    folder.mkdir()
    for i,case in enumerate(cases):
        source=verify.HERE/case
        evaluation=json.loads((source/"evaluation.json").read_text())
        assert len(evaluation["FAIL_TO_PASS"])==1
        target=evaluation["FAIL_TO_PASS"][0]
        paths=sorted(set(t.split("::")[0] for t in evaluation["FAIL_TO_PASS"]+evaluation["PASS_TO_PASS"]))
        if verify.package(case)=="django":
            cmd=["tests/runtests.py","--parallel=1","--verbosity=2",target.split("(")[1].rsplit(".",2)[0]]
        else:
            cmd=["-m","pytest","--color=no","-v","--tb=short","-p","no:cacheprovider",*paths]
        for red in (0,1):
            root=folder/f'case{i}-{red}'
            verify.clean(case,root)
            if red:subprocess.run(["git","apply","--whitespace=nowarn",source/"tests.diff"],cwd=root,check=True)
            script=folder/f'run{i}-{red}'
            script.write_text(f"""set -eu
out=$PWD/status{i}
before=$EPOCHREALTIME
trap 'printf "%s %s %s\\n" "$before" "$EPOCHREALTIME" "$?" > "$out"' EXIT
cd {shlex.quote(str(root))}
export TZ=UTC LC_ALL=C.UTF-8 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 TERM=dumb COLUMNS=160 LANG=C.UTF-8
export PYTHONPATH="$PWD/{verify.pythonpath(case)}" PATH="{verify.envdir(case)}/bin:/usr/bin:/bin"
{shlex.join([str(verify.envdir(case)/"bin/python"),"-B",*cmd])}
""")
        print(case,"ready",flush=True)

def stream(handler,items):
    handler.send_response(200)
    handler.send_header("Content-Type","text/event-stream")
    handler.end_headers()
    def emit(kind,**data):
        raw=json.dumps(dict(type="response."+kind,**data)).encode()
        handler.wfile.write(b"data: "+raw+b"\n\n")
    i=handler.server.index
    emit("created",response=dict(id=f"resp_{i}",status="in_progress"))
    for j,item in enumerate(items):
        item.update(id=f"item_{i}_{j}",status="completed")
        emit("output_item.done",output_index=j,item=item)
    emit("completed",response=dict(id=f"resp_{i}",status="completed",output=items))

class Serve(replay.Replay):
    def do_POST(self):
        arrived=clock()
        raw=self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers.get("Content-Encoding")=="zstd":
            raw=subprocess.check_output(["zstd","-qd"],input=raw,timeout=10)
        req=json.loads(raw)
        run=self.server
        run.index+=1
        if run.index==1:
            run.start=clock()
            batch=[]
            for i,cmd in enumerate(run.commands):
                batch.append(dict(type='function_call',name='exec_command',call_id=f'c_{i}',
                      arguments=json.dumps(dict(cmd=cmd,yield_time_ms=30000,max_output_tokens=16000))))
            stream(self,batch)
            return
        run.end=arrived
        run.outputs={x["call_id"]:x["output"] for x in req['input'] if x['type']=='function_call_output'}
        stream(self,[dict(type="message",role="assistant",content=[dict(type="output_text",text="DONE")])])

def run(arm,mask):
    red=[int(i) for i in mask]
    cmds=['bash '+shlex.quote(str(folder/f'run{i}-{r}')) for i,r in enumerate(red)]
    with tempfile.TemporaryDirectory(dir=Path.home()) as tmp:
        home=Path(tmp)
        root=home/'job'
        root.mkdir()
        (home/'.codex').mkdir()
        for name in ('.profile','.bashrc'):
            rc=Path('/etc/skel')/name
            if rc.exists():shutil.copy(rc,home)
        env=dict(HOME=tmp,CODEX_HOME=str(home/'.codex'), LANG="C.UTF-8",SHELL="/bin/bash",
                 PATH="/usr/local/bin:/usr/bin:/bin",USER=os.environ['USER'])
        with HTTPServer(('127.0.0.1',0),Serve) as server:
            server.index=0
            server.profile='t3os' if arm=='t3os' else 'shell'
            server.sandbox='workspace-write'
            grouped=arm in ('check2','check4','batch')
            if arm=='batch':
                shell='failed=0; pids=(); for c in "$@"; do bash -eo pipefail -c -- "$c" & pids+=($!); done; for id in "${pids[@]}";do wait "$id" || failed=1;done; exit "$failed"'
                server.commands=[shlex.join(["bash","-c",shell,"bash",*cmds])]
            elif grouped:
                server.commands=[shlex.join([str(checker),"-j",arm[-1],*cmds])]
            else:server.commands=cmds
            command=replay.client(server,hook)
            t=threading.Thread(target=server.serve_forever,args=(.02,),daemon=True)
            t.start()
            try:
                before=replay.cpu()
                start=clock()
                cli=subprocess.run(command,cwd=root,env=env,capture_output=True,stdin=subprocess.DEVNULL,timeout=145)
                end=clock()
                cost=replay.cpu()-before
                peak=int((stats/'memory.peak').read_text())/1048576
            finally:
                server.shutdown()
                t.join()
            if cli.returncode or server.index!=2:raise RuntimeError((cli.returncode,server.index,cli.stderr[-200:]))
            output=[server.outputs[f'c_{i}'] for i in range(len(server.commands))]
            checks=[list(map(float,(root/f'status{i}').read_text().split())) for i in range(len(cmds))]
            statuses=[int(v[2]) for v in checks]
            ok=statuses==red
            points=sorted([(a,1) for a,_,_ in checks]+[(b,-1) for _,b,_ in checks])
            level=concurrent=0
            for _,delta in points:
                level+=delta
                concurrent=max(level,concurrent)
            reports=[re.search(r'Process exited with code (-?\d+)',res) for res in output]
            ok=ok and all(reports) and [int(r[1]) for r in reports]==([int(any(red))] if grouped else red)
            all_text=''.join(output)
            for i,(case,r) in enumerate(zip(cases,red),1):
                if arm.startswith("check"):
                    label=f"FAIL {i} (exit 1," if r else f"PASS {i}"
                    ok=ok and label in all_text
                if r:
                    name=json.loads((verify.HERE/case/"evaluation.json").read_text())["FAIL_TO_PASS"][0]
                    ok=ok and name.split("::")[-1].split(" ")[0] in all_text
            print(json.dumps(dict(arm=arm,mask=mask,ok=bool(ok),exits=statuses,native_requests=len(output),
                 observed_parallelism=concurrent,tool_ms=ms(server.end-server.start),wall_ms=ms(end-start),cpu_ms=ms(cost),
                 peak_mib=round(peak,1),bytes=len(all_text.encode()))))
            if not ok:
                print([s[:120]+' ... '+s[-245:] for s in output],file=sys.stderr)
                raise SystemExit(1)
if __name__=='__main__':
    if sys.argv[1]=='init':setup()
    else:run(*sys.argv[1:])

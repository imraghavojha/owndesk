"""Check what the Codex client actually sends back after four independent code reads."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import hashlib, itertools, json, os, resource, shutil, subprocess as sp, sys, tempfile, threading, time
import trial

clock=time.monotonic
hook=Path(os.environ["T3"])/"stick/root/usr/local/lib/t3os/agent-shell.sh"
assert hashlib.sha256(hook.read_bytes()).hexdigest()==trial.replay.HOOK_SHA256
files=[f"apps/server/src/vcs/{name}.ts" for name in
       ("GitVcsDriverCore","GitVcsDriverCore.test","GitVcsDriver","VcsStatusBroadcaster")]


class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def do_POST(self):
        run=self.server
        t=clock()
        raw=self.rfile.read(int(self.headers["content-length"]))
        if self.headers.get("Content-Encoding")=="zstd":
            raw=sp.check_output(["zstd","-qd"],input=raw,timeout=10)
        run.bytes.append(len(raw))
        body=json.loads(raw)
        i=len(run.bytes)-1
        if i:
            run.cost.append(round(1000*(t-run.sent),3))
            for item in body["input"]:
                if item["type"]=="function_call_output":
                    run.results[item["call_id"]]=item["output"]
        if i<len(run.plan):
            items=[trial.replay.request_item(index,run.commands[index],run.profile,"coding")
                   for index in run.plan[i]]
        else:
            items=[dict(type="message",role="assistant",content=[dict(type="output_text",text="DONE")])]
        for j,item in enumerate(items):
            item.update(id=f"item_{i}_{j}",status="completed")
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()

        def event(kind,**rest):
            payload=json.dumps(dict(type="response."+kind,**rest)).encode()
            self.wfile.write(b"data: "+payload+b"\n\n")

        event("created",response=dict(id=f"r{i}",status="in_progress"))
        run.sent=clock()
        for j,item in enumerate(items):
            event("output_item.done",output_index=j,item=item)
        event("completed",response=dict(id=f"r{i}",status="completed",output=items))


def cpu():
    return sum(sum(resource.getrusage(k)[:2]) for k in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN))


def measure(root,n,mode,transport,trip):
    commands=[f"head -n {n} {p}" for p in files]
    # Read the expected bytes directly, with no client or shell truncation.
    expected=[b"".join((root/p).read_bytes().splitlines(True)[:n]).decode() for p in files]
    assert all(len(s.splitlines())==n for s in expected)
    if mode=="one":
        commands=[" && ".join(commands)]
    with tempfile.TemporaryDirectory() as d, HTTPServer(("127.0.0.1",0),Provider) as srv:
        srv.results={}
        srv.bytes,srv.cost=[],[]
        srv.profile=transport
        srv.sandbox="read-only"
        srv.commands=commands
        srv.plan=[list(range(len(commands)))] if mode!="sequential" else [[k] for k in range(len(commands))]
        cmd=trial.replay.client(srv,hook)
        config=Path(d)/".codex"
        config.mkdir()
        env=dict(HOME=d,CODEX_HOME=str(config),USER=os.environ["USER"],LANG="C.UTF-8",
                 PATH="/usr/local/bin:/usr/bin:/bin",SHELL="/bin/bash")
        thread=threading.Thread(target=srv.serve_forever,args=(.02,),daemon=True)
        thread.start()
        try:
            base=cpu()
            start=clock()
            r=sp.run(cmd,cwd=root,stdin=sp.DEVNULL,capture_output=True,env=env,timeout=70)
            end=clock()
            cost=cpu()-base
        finally:
            srv.shutdown()
            thread.join()
        if r.returncode or len(srv.cost)!=len(srv.plan) or len(srv.results)!=len(commands):
            raise RuntimeError((r.returncode,len(srv.cost),len(srv.results),r.stderr.decode()[-300:]))
    seen=[]
    for index in range(len(commands)):
        v=srv.results[f"call_{index}"]
        if transport=="work":
            v="".join(item.get("text","") for item in v[1:])
            status,_,v=v.partition("\n")
            assert status=="exit 0",status[:100]
        else:
            head,_,v=v.partition("Output:\n")
            assert "Process exited with code 0\n" in head,head[:120]
        seen.append(v)
    actual="".join(seen)
    target="".join(expected)
    complete=[chunk in actual for chunk in expected]
    exact=target==actual
    print(json.dumps(dict(mode=mode,lines=n,trial=trip,tool=transport,calls=len(commands),
           requests=srv.bytes,dispatch_ms=srv.cost,wall_ms=round(1000*(end-start),2),
           cpu_ms=round(1000*cost,2),expected=len(target.encode()),received=len(actual.encode()),
           complete=complete,exact=exact,sha256=hashlib.sha256(target.encode()).hexdigest())),flush=True)


if __name__=="__main__":
    root=Path(sys.argv[1]).resolve()
    for t,order in enumerate(itertools.permutations(["sequential","parallel","one"])):
        for n in ([24,96,240,384] if t%2==0 else [384,240,96,24]):
            for transport in (["t3os","work"] if t%2==0 else ["work","t3os"]):
                for mode in order:
                    measure(root,n,mode,transport,t)

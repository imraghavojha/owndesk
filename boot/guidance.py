"""Inspect which instructions reach a fresh client. Only counts and timing leave the driver."""
import json, os, shutil, subprocess as sp, sys, tempfile, threading, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        raw=self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers.get("Content-Encoding")=="zstd":
            raw=sp.check_output(["zstd","-qd"],input=raw,timeout=8)
        self.server.seen.append(json.loads(raw))
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        message=dict(id="done",type="message",role="assistant",status="completed",content=[dict(type="output_text",text="done")])
        for event,body in [("created",dict(response=dict(id="reply",status="in_progress"))),
                           ("output_item.done",dict(output_index=0,item=message)),
                           ("completed",dict(response=dict(id="reply",status="completed",output=[message])))]:
            self.wfile.write(b"data: "+json.dumps(dict(type="response."+event,**body)).encode()+b"\n\n")


def request(root,home,config,args):
    with HTTPServer(("127.0.0.1",0),Provider) as server:
        server.seen=[]
        thread=threading.Thread(target=server.serve_forever,args=(.03,),daemon=True)
        thread.start()
        proc=[shutil.which("codex"),"exec","--skip-git-repo-check","--sandbox","workspace-write",
              "--approvals-reviewer","auto-review","--ephemeral","--no-read-memories","--no-subagents","--json",
              "--web-search","disabled","--model","gpt-6.3-astra","-c",'model_provider="fixture"',
              "-c",'model_providers.fixture={name="Local",wire_api="responses",base_url="http://127.0.0.1:%s/v1"}'%server.server_port]
        for f in ["apps","plugins","browser_use","image_generation","mcp_connection_sharing"]:
            proc += ["--disable",f]
        proc += [*args,"Finish with done."]
        env=dict(HOME=str(home),LANG="C.UTF-8",PATH="/usr/local/bin:/usr/bin:/bin",SHELL="/bin/bash",USER=os.environ["USER"])
        if config!=home/".codex":env["CODEX_HOME"]=str(config)
        try:
            t=time.perf_counter()
            p=sp.run(proc,cwd=root,env=env,stdin=sp.DEVNULL,capture_output=True,timeout=40)
            dt=round(1000*(time.perf_counter()-t),2)
        finally:
            server.shutdown()
            thread.join()
        if p.returncode:raise RuntimeError((p.returncode,p.stderr[-240:]))
        assert len(server.seen)==1
        raw=server.seen[0]
        return raw,dt

def inspect(folder,case,mode,guide,manifest):
    home=folder/"user"
    config=(home/".codex") if mode!="custom" else (folder/"tools/config")
    config.mkdir(parents=True)
    home.mkdir(exist_ok=True)
    project=folder/"project"
    sp.run(["git","init","-q",project],check=True)
    project_file=project/"AGENTS.md"
    project_file.write_text("Project guidance ID orbit-5174.\n")
    work=project/"src"
    work.mkdir()
    agent=config/"AGENTS.md"
    if case=="existing": agent.write_text("Keep existing guidance river-164.\n")
    if case=="override": (config/"AGENTS.override.md").write_text("Keep user override plant-073.\n")
    if case in ("link","existing","override"):
        p=sp.run(["ln","-sT",guide,agent],capture_output=True)
        assert (p.returncode!=0)==(case=="existing")
    if case=="user":
        (config/"config.toml").write_text("developer_instructions = "+json.dumps(guide.read_text())+"\n")
    args=["--ignore-user-config"] if mode=="ignored" else []
    if case=="config":args+=["-c","developer_instructions="+json.dumps(guide.read_text())]
    if case=="manifest":args+=["-c","developer_instructions="+json.dumps(manifest.read_text()),"-c","features.shell_snapshot=false"]
    raw,dt=request(work,home,config,args)
    text=json.dumps(raw,ensure_ascii=False)
    return dict(client=mode,setup=case,ms=dt,bytes=len(text.encode()),project=text.count("orbit-5174"),
                guide=text.count("owndesk-job --help"), existing=text.count("river-164"),
                override=text.count("plant-073"), reference=text.count("t3os guide catches"))

if __name__=="__main__":
    guide=Path(sys.argv[1]).resolve()
    manifest=Path(sys.argv[2]).resolve()
    kind=sys.argv[3] if len(sys.argv)>3 else "plain"
    assert kind in ("plain","managed","system")
    for mode in ["normal","custom","ignored"]:
        for case in (("stock","link","existing","override","user","config","manifest") if kind=="plain" else ("stock","existing","override","user")):
            with tempfile.TemporaryDirectory() as tmp:
                result=inspect(Path(tmp),case,mode,guide,manifest)
                result["layer"]=kind
                print(json.dumps(result),flush=True)

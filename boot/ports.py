"""Same-port HTTP integration checks in independent working directories."""
import http.client, http.server, json, os, pathlib, socket, sqlite3, statistics, subprocess, sys, tempfile, threading, time, shlex

def run_case(port, label):
    db=sqlite3.connect(":memory:")
    db.execute("CREATE TABLE probe(s)")
    db.execute("INSERT INTO probe VALUES(?)",(label,))
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            result=db.execute("select s from probe").fetchone()[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(result.encode())
    with http.server.HTTPServer(("127.0.0.1",port), Handler) as svc:
        svc.timeout=3
        got=[]
        def request():
            for i in range(5):
                c=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
                c.request("GET", "/query")
                r=c.getresponse()
                assert r.status==200
                got.append(r.read().decode())
                c.close()
        t=threading.Thread(target=request)
        t.start()
        for i in range(5): svc.handle_request()
        t.join()
        assert got==[label]*5
        pathlib.Path(label).write_text(json.dumps(got))
if len(sys.argv)>1:
    run_case(int(sys.argv[1]),sys.argv[2]);sys.exit()
def open_port():
    with socket.socket() as port:
        port.bind(("127.0.0.1",0))
        return port.getsockname()[1]
def batch(mode):
    port=open_port()
    with tempfile.TemporaryDirectory() as tmp:
        cmds=[]
        for i in range(4):
            directory=pathlib.Path(tmp)/str(i)
            directory.mkdir()
            prefix=["bwrap","--unshare-net","--dev-bind","/","/","--"] if mode=="private" else []
            argv=prefix+[sys.executable,"-IB",os.path.abspath(__file__),str(port if mode!="distinct" else open_port()),"job"+str(i)]
            cmds.append("cd "+shlex.quote(str(directory))+" && "+shlex.join(argv))
        begin=time.perf_counter()
        p=subprocess.run(["agent-check","-j","1" if mode=="serial" else "4",*cmds],text=True,capture_output=True,cwd=tmp,timeout=45)
        elapsed=time.perf_counter()-begin
        ok=sum((d:=pathlib.Path(tmp)/str(i)/("job"+str(i))).is_file() and json.loads(d.read_text())==["job"+str(i)]*5 for i in range(4))
        assert p.returncode==(1 if ok!=4 else 0),(p.returncode,p.stderr[:180])
        if mode!="compete": assert ok==4,p.stdout[:230]
        if ok<4:assert "Address already in use" in p.stdout
        print(json.dumps(dict(mode=mode,ok=ok,seconds=round(elapsed,4))),flush=True)

for i in range(4):
    modes=["serial","private","distinct","compete"]
    for m in modes[i:]+modes[:i]:batch(m)

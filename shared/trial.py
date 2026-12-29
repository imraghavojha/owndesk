"""One instance, many threads, one local deterministic provider per workspace."""
import argparse, json, os, shutil, subprocess, sys, tempfile, threading, time
from contextlib import ExitStack
from http.server import HTTPServer
from pathlib import Path

sys.path.insert(0,str(Path('bench/agents').resolve()))
import replay, workloads

clock = replay.clock
ms = replay.ms
scope = Path("/sys/fs/cgroup" + Path("/proc/self/cgroup").read_text().strip().removeprefix("0::"))

def sample():
    stat = dict(line.split() for line in (scope/"cpu.stat").read_text().splitlines())
    memory = dict(line.split() for line in (scope/"memory.stat").read_text().splitlines())
    return int(stat['usage_usec'])/1e6,round(int(memory['anon'])/1048576,1)

def request(p,method,params,num=None):
    msg = dict(method=method, params=params)
    if num is not None:
        msg['id']=num
    p.stdin.write(json.dumps(msg)+'\n')
    p.stdin.flush()

def wait(p,count,turns=False):
    found={}
    for line in p.stdout:
        msg=json.loads(line)
        if 'error' in msg:
            raise RuntimeError(str(msg['error'])[:350])
        if 'id' in msg:
            if 'method' in msg:
                raise RuntimeError(msg['method'])
            if not turns:
                found[msg['id']]=msg['result']
        if msg.get('method')=='turn/completed':
            params=msg['params']
            turn=params['turn']
            if turn['status']!='completed':
                raise RuntimeError(str(turn.get('error'))[:320])
            found[params['threadId']]=clock()
        if len(found)==count:
            return found
    raise RuntimeError("server closed")

def prepare(server,root,hook,seed,args):
    server.task,server.profile,server.sandbox=args.task,args.profile,args.sandbox
    server.index,server.calls=0,[]
    server.steps=list(workloads.coding(root,seed) if args.task=='coding' else
                      workloads.analysis(root,seed,args.sandbox=='danger-full-access'))
    cfg={'model_providers.localtest': dict(name='fixture',wire_api='responses',
             base_url=f'http://127.0.0.1:{server.server_port}/v1', request_max_retries=0, stream_max_retries=0),
         'shell_environment_policy.set.T3_CODE_THREAD_ID':f'fixture-{seed}',
         'tools.update_plan.enabled':True,'mcp_optional_startup_grace_ms':10000}
    if args.profile=='t3os':
        cfg.update({'features.shell_snapshot':False,
            'shell_environment_policy.set.BASH_ENV':str(hook),
            'shell_environment_policy.set.T3OS_AGENT':'codex'})
    if args.profile=='nonlogin':
        cfg['allow_login_shell']=False
    if args.profile=='work':
        cmd=[str(replay.WORK_TOOL)]
        if args.sandbox!='danger-full-access':
            cmd=[replay.CODEX,'sandbox','-c',f'sandbox_mode="{args.sandbox}"','--',*cmd]
        cfg['mcp_servers.work']=dict(command=cmd[0],args=cmd[1:],env={'T3_CODE_THREAD_ID':f'fixture-{seed}'},
                    default_tools_approval_mode="approve",required=True,startup_timeout_sec=30)
    return dict(model='gpt-6.3-astra',modelProvider='localtest',cwd=str(root),config=cfg,
                ephemeral=True,sandbox=args.sandbox,approvalPolicy='never')

def group(steps, task):
    names, code, expected = zip(*steps)
    if task == "coding":
        # Stop on the first unexpected exit. Each command keeps its original status logic.
        source = " && echo __END_STEP__ && ".join("{\n" + cmd + "\n}" for cmd in code)
    else:
        source = "\nprint('__END_STEP__')\n".join(code)
    return [("/".join(names), source, tuple(str(x) for x in expected))]


def cohort(folder,hook,args,cpu=replay.cpu):
    env=dict(HOME=str(folder), CODEX_HOME=str(folder/'.codex'), USER=os.environ['USER'],
             SHELL='/bin/bash', PATH='/usr/local/bin:/usr/bin:/bin', LANG='C.UTF-8')
    (folder/'.codex').mkdir(exist_ok=True)
    for name in ('.profile','.bashrc'):
        file=Path('/etc/skel')/name
        if file.exists():shutil.copy(file,folder)
    cmd=[replay.CODEX,'app-server','--listen','stdio://']
    for feature in ('apps','plugins','browser_use','image_generation','mcp_connection_sharing'):
        cmd+=['--disable',feature]
    with ExitStack() as stack:
        cases=[]
        for i in range(args.agents):
            root=folder/f'workspace-{args.seed+i}'
            root.mkdir()
            server=stack.enter_context(HTTPServer(('127.0.0.1',0),replay.Replay))
            params=prepare(server,root,hook,args.seed+i,args)
            thread=threading.Thread(target=server.serve_forever,args=(.02,),daemon=True)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            cases.append((root,server,params))
        base=cpu()
        schedules=[s.steps for _,s,_ in cases]
        start=clock()
        with subprocess.Popen(cmd,cwd=folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              env=env,text=True,bufsize=1) as p:
            request(p,"initialize",dict(clientInfo=dict(name='bench',version='1')),0)
            wait(p,1)
            request(p,"initialized",{})
            ready=clock()
            for i,(_,_,params) in enumerate(cases,1):
                request(p,"thread/start",params,i)
            opens=wait(p,args.agents)
            ids=[opens[i]['thread']['id'] for i in range(1,args.agents+1)]
            launch=clock()
            launch_cpu,start_ram=sample()
            turns=[]
            for r in range(3):
                if r and getattr(args,"pause",0):
                    time.sleep(args.pause)
                for k,(_,server,_) in enumerate(cases):
                    server.index=0
                    server.offset=5*r
                    server.calls=[]
                    steps=schedules[k][4*r:4*(r+1)]
                    server.steps=group(steps,args.task) if args.group else steps
                before_cpu,_=sample()
                before=clock()
                for i,tid in enumerate(ids,1):
                    request(p,'turn/start',dict(threadId=tid,input=[dict(type='text',text=f'Perform stage {r+1}.')]),100*(r+1)+i)
                completed=wait(p,args.agents,turns=True)
                end=clock()
                cost,ram=sample()
                sessions=[]
                for tid,(root,server,_) in zip(ids,cases):
                    if len(server.calls)!=len(server.steps) or not all(c['ok'] for c in server.calls):
                        raise RuntimeError([c['name'] for c in server.calls if not c['ok']])
                    sessions.append(dict(first_ms=ms(server.first-before),total_ms=ms(completed[tid]-before),calls=server.calls))
                turns.append(dict(r=r,wall_ms=ms(end-before),cpu_ms=ms(cost-before_cpu),ram_mib=ram,sessions=sessions))
            p.stdin.close()
            p.wait(timeout=15)
        stop=clock()
        allcpu=cpu()
        if args.task=='coding':
            for tree,_,_ in cases:workloads.verify(tree)
        return dict(arm=args.profile+("-group" if args.group else ""),task=args.task,agents=args.agents,mode=args.sandbox,seed=args.seed,
            init_ms=ms(ready-start),open_ms=ms(launch-ready),wall_ms=ms(end-start),start_ram=start_ram,
            turn_ms=ms(end-launch),exit_ms=ms(stop-end),active_cpu_ms=ms(cost-base),
            cpu_ms=ms(allcpu-base),turn_cpu_ms=ms(cost-launch_cpu),ram_mib=ram,turns=turns)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('profile',choices=['t3os','shell','work','nonlogin'])
    p.add_argument('task',choices=['coding','analysis'])
    p.add_argument('agents',type=int,choices=[1,2,4])
    p.add_argument('--seed',type=int,default=35)
    p.add_argument('--full-access',action='store_true')
    p.add_argument('--group',action='store_true')
    args=p.parse_args()
    args.sandbox='danger-full-access' if args.full_access else 'workspace-write' if args.task=='coding' else 'read-only'
    hook=Path(os.environ['T3'])/'stick/root/usr/local/lib/t3os/agent-shell.sh'
    assert replay.hashlib.sha256(hook.read_bytes()).hexdigest()==replay.HOOK_SHA256
    with tempfile.TemporaryDirectory(dir=Path.home()) as d:
        print(json.dumps(cohort(Path(d),hook,args)),flush=True)

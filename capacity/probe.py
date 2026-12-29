import os, statistics, time, json, resource, subprocess, sys
from pathlib import Path
ref = "nproc\nfree -h\ncat /proc/pressure/{cpu,memory}\nsystemctl --user show \"$(basename \"$(cut -d: -f3 /proc/self/cgroup)\")\" -p MemoryCurrent -p EffectiveMemoryHigh -p EffectiveMemoryMax\ndf -h ."
tool = Path(__file__).resolve().with_name("capacity-awk")
base = Path("/sys/fs/cgroup"+Path("/proc/self/cgroup").read_text().strip()[3:])
def bench(n):
    commands=dict(t3os=ref,owndesk=str(tool))
    for i in range(n):
        for key in (["t3os","owndesk"] if i%2==0 else ["owndesk","t3os"]):
            def cpu():
                return int((base/"cpu.stat").read_text().split()[1])/1e6
            u=cpu()
            t=time.perf_counter()
            data=subprocess.check_output(["bash","-ec",commands[key]],stdin=subprocess.DEVNULL,text=True,timeout=10)
            dt=time.perf_counter()-t
            cost=cpu()-u
            assert len(data)>50
            print(json.dumps(dict(i=i,arm=key,ms=round(dt*1000,3),cpu_ms=round(cost*1000,3),
                size=len(data.encode()),lines=len(data.splitlines()),max_visible='256 MiB' in data or 'EffectiveMemoryMax=268435456' in data
                ,quota_visible="1.25" in data.splitlines()[0])),flush=True)
def nested():
    assert base.name.startswith('owndesk-budget-') and base.name.endswith('.scope'),base
    left=base/'builder'
    right=base/'other'
    for d in (left,right):d.mkdir()
    (left/'cgroup.procs').write_text(str(os.getpid()))
    (base/'cgroup.subtree_control').write_text('+memory +cpu')
    (left/'memory.max').write_text(str(205*1024*1024))
    (left/'cpu.max').write_text('250000 100000')
    def call():
        out=subprocess.check_output([tool],text=True,timeout=12)
        print(out.strip())
        assert "quota 1.25 cores" in out and "/192 MiB including cache (parent)" in out
        return out
    assert "/205 MiB including cache (current)" in call()
    code="""import sys,os
open(sys.argv[1], 'w').write(str(os.getpid()))
mem=bytearray(92*1024**2)
print("ready",flush=True)
sys.stdin.readline()"""
    with subprocess.Popen([sys.executable,'-ISc',code,str(right/'cgroup.procs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        try:
            assert child.stdout.readline()==b'ready\n'
            result=call()
            assert "/256 MiB including cache (parent)" in result
            used=int(result.split("memory.max ")[1].split('/')[0])
            assert 90 < used < 175,used
        finally:child.stdin.close()
    print('PASS parent CPU and RAM limits, sibling usage, tighter child max')
if sys.argv[1]=='nested':nested()
else:bench(int(sys.argv[1]))

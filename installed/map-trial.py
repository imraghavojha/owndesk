from pathlib import Path
import subprocess as sub, os, sys, time, json, resource, random, select
from contextlib import ExitStack
import runpy
live=runpy.run_path("direct/apps.py")
clock=time.perf_counter
def child_cpu():
    t=resource.getrusage(resource.RUSAGE_CHILDREN)
    return 1000*(t.ru_utime+t.ru_stime+time.process_time())
tk='''
import tkinter as t,sys,time,os
time.sleep(float(sys.argv[1]))
r=t.Tk()
r.title("note-"+str(os.getpid()))
def mapped(event):
    if event.widget==r: print(time.perf_counter(),flush=True)
r.bind("<Map>",mapped)
r.after(6000,r.destroy)
r.mainloop()
'''
def spawn(stack,command,**kwargs):
    p=stack.enter_context(sub.Popen(command,start_new_session=True,**kwargs))
    stack.callback(p.terminate)
    return p
def trial(arm,delay,i,pids):
    with ExitStack() as stack:
        start=clock()
        p=spawn(stack,[sys.executable,'-IB','-c',tk,str(delay)],stdout=sub.PIPE)
        cpu=child_cpu()
        if arm.startswith("direct"):
            row=live['wait_window']('python3',p.pid,set(pids.split()),3,new_only=True)
            w=sub.CompletedProcess([],0 if row else 124,row.xid if row else '')
        else:
            w=sub.run([sys.executable,'-IB',arm+'/apps.py','wait',str(p.pid),'3',pids,'python3'],timeout=5,capture_output=True,text=True)
        end=clock()
        used=child_cpu()-cpu
        mapped=float(p.stdout.readline()) if select.select([p.stdout],[],[],2)[0] else 0
        name=sub.check_output(['xdotool','getwindowname',w.stdout.strip()],text=True).strip() if w.returncode==0 else ''
        print(json.dumps(dict(arm=arm,delay=delay,i=i,ok=name=='note-'+str(p.pid) and int(sub.check_output(['xdotool','getactivewindow']))==int(w.stdout.strip(),16) and mapped>0,rc=w.returncode,cpu=used,elapsed=(end-start)*1000,after=(end-mapped)*1000)),flush=True)
with ExitStack() as outer:
    spawn(outer,['openbox','--sm-disable'],stdout=sub.DEVNULL,stderr=sub.DEVNULL)
    time.sleep(.52)
    stable=spawn(outer,[sys.executable,'-IB','-c','import tkinter; r=tkinter.Tk();r.title("reminder"); r.after(200000,r.destroy); r.mainloop()'])
    import re
    pids=''
    for _ in range(60):
        pids=' '.join(f"{int(x,16):#010x}" for x in re.findall(rb'0x[0-9a-fA-F]+',sub.check_output(['xprop','-root','_NET_CLIENT_LIST'])))
        if pids: break
        time.sleep(.05)
    assert pids
    plan=[(delay,i) for i in range(int(sys.argv[1])) for delay in [0,.105,.22,.46]]
    rng=random.Random(287714)
    rng.shuffle(plan)
    for delay,i in plan:
        arms=sys.argv[2:]
        k=(i//2)%len(arms)
        arms=arms[k:]+arms[:k]
        for arm in (arms if i%2==0 else reversed(arms)):
            trial(arm,delay,i,pids)



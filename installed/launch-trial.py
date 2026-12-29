"""Launch an application via ordinary MCP launch() and check the returned XID against its focused window."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sys,os,json,time,re,threading,subprocess,hashlib
sys.path.insert(0,str(Path.home()/'lab'))
from client import Desktop, CLI, PLAN, until
from metrics import now, milliseconds, counters, spent, require
from tasks import file_grade
from run import reason

assert Path.home()==Path('/home/labbox') and PLAN['native_keys']
version=CLI.resolve().parents[1].name
round_id,width,label=map(int,sys.argv[1:4])
assert width in (1,2,4)
kind=sys.argv[4]
assert kind in ('mousepad','second','tk','chrome','calc','galculator')
def setup(d,tag):
    path=Path.home()/tag
    if kind in ('mousepad','second'):
        path=path.with_suffix('.txt')
        path.touch(exist_ok=False)
        if kind=='second':
            other=path.with_suffix('.reminder.txt')
            other.write_text('do not change\n')
            d.launch(other)
        return path.name,['mousepad','--disable-server',str(path)]
    if kind=='tk':
        return tag,[sys.executable,'-IB','-c',f"import tkinter; root=tkinter.Tk();root.title({tag!r});root.mainloop()"]
    if kind=='chrome':
        path=path.with_suffix('.html')
        path.write_text('<!doctype html><title>'+tag+'</title><input autofocus>')
        return tag,['chrome',path.as_uri()]
    if kind=='calc':
        path=path.with_suffix('.ods')
        path.touch(exist_ok=False)
        return path.name,['libreoffice','--calc',str(path)]
    if kind=='galculator':return 'galculator',['galculator']
def before(desks,i):
    tag=f'open-{kind}-{label}-{version}-{round_id}-{width}-{i}'
    d=desks[i]=Desktop('box',tag,width,[])
    d.start();d.screen()
    return setup(d,tag)

def check(i):
    d=desks[i]
    expected,command=tests[i]
    row=dict(ok=False,i=i,accepted=False)
    start=now()
    try:
        answer=d.python(f"log(launch(*{command!r}))","open")
        row['reply_ms']=milliseconds(start)
        xid=re.search(r'^0x[0-9a-f]+',answer,re.M)
        row['matched']=expected in answer
        row['accepted']=bool(xid and 'No new app window appeared' not in answer)
        require(row['accepted'],'unmatched')
        d.focus(expected)
        active=int(d.read('xdotool','getactivewindow').strip())
        require(active==int(xid[0],16),'wrong-xid')
        row['active_ms']=milliseconds(start)
        if kind in ('mousepad','second'):
            content=f'Authorized check {i} for {round_id}. Tea and coffee.'
            d.keys((content,),'ctrl+s',stage='save')
            path=Path.home()/expected
            file_grade(row,'saved',path,content)
            if kind=='second':
                require(path.with_suffix('.reminder.txt').read_text()=='do not change\n','decoy')
        row['ok']=True
    except Exception as e:
        row['error']=reason(e)
    row['total_ms']=milliseconds(start)
    return row

desks=[None]*width
with ThreadPoolExecutor(max_workers=width) as pool:
    try:
        tests=list(pool.map(lambda i:before(desks,i),range(width)))
        time.sleep(.075)
        cpu0=counters()
        start=now()
        results=list(pool.map(check,range(width)))
        elapsed=milliseconds(start)
        usage=spent(cpu0)
    finally:
        list(pool.map(lambda d: d and d.stop(),desks))
print(json.dumps(dict(round=round_id,version=version,width=width,kind=kind,results=results,wall_ms=elapsed,cpu=usage)))


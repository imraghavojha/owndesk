"""One fresh calculation per disposable private desktop. Require the live app's clipboard."""
from pathlib import Path
import json,os,random,re,subprocess,sys,time
sys.path.insert(0,str(Path.home()/'lab'))
from client import Desktop, CLI, PLAN, until
from metrics import now,milliseconds,require
from run import reason

arm,seed,first,count=sys.argv[1:]
seed,first,count=map(int,(seed,first,count))
assert arm in ('box','t3') and Path.home()==Path('/home/lab'+arm)
assert (Path.home()/'.paired-disposable').is_file() and PLAN['native_keys']
version=PLAN['t3'][:9] if arm=='t3' else CLI.resolve().parents[1].name
rng=random.Random(seed)
for i in range(first+count):
    a,b=rng.randint(10,999),rng.randint(10,999)
    if i<first:continue
    operator=('+','*','-')[i%3]
    if operator=='-' and a<b:a,b=b,a
    expected=str({'+':a+b,'-':a-b,'*':a*b}[operator])
    expression=f'{a}{operator}{b}'
    row=dict(arm=arm,version=version,seed=seed,i=i,expression=expression,expected=expected,ok=False)
    calls=[]
    d=Desktop(arm,f'grade-arithmetic-{version}-{seed}-{i}',1,calls)
    t=now()
    try:
        d.start()
        d.screen()
        row['desktop_ms']=milliseconds(t)
        if arm=='t3':
            d.text('launch','open',command='galculator')
        else:
            d.python("launch('galculator',wait=0)",'open')
        d.focus('galculator')
        pid=int(d.read('xdotool','getactivewindow','getwindowpid').strip())
        require(Path(f'/proc/{pid}/exe').samefile('/usr/bin/galculator'),'application')
        require(not d.read('xclip','-o','-selection','clipboard').strip(),'nonempty')
        row['ready_ms']=milliseconds(t)
        u=now()
        d.keys((expression,),'Return','ctrl+c',stage='calculate')
        row['input_ms']=milliseconds(u)
        observed=until(lambda:d.read('xclip','-o','-selection','clipboard').strip(),'no-value',3)
        require(bool(re.fullmatch(r'[-0-9,+.eE]{1,40}',observed)),'unreadable')
        row['observed']=observed
        require(d.read('xdotool','getactivewindow','getwindowpid').strip()==str(pid),'focus')
        row['finish_ms']=milliseconds(t)
        # Independently copy again after GTK finishes animating the keys.
        time.sleep(.4)
        env=dict(os.environ,DISPLAY=d.display)
        if arm=='box':
            env['XAUTHORITY']=d.xauth
        subprocess.run(['xclip','-selection','clipboard'],env=env,input=b'ungraded',
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=4,check=True)
        subprocess.run(['xdotool','key','ctrl+c'],env=env,check=True,timeout=4)
        def reread():
            value=d.read('xclip','-o','-selection','clipboard').strip()
            return value if value!='ungraded' else ''
        settled=until(reread,'reread-value',3)
        require(bool(re.fullmatch(r'[-0-9,+.eE]{1,40}',settled)),'reread-format')
        row['settled']=settled
        require(d.read('xdotool','getactivewindow','getwindowpid').strip()==str(pid),'reread-focus')
        require(observed==settled==expected,'answer')
        row['ok']=True
    except Exception as exc:
        row['error']=reason(exc)
    finally:
        row.setdefault('finish_ms',milliseconds(t))
        stop=now()
        try:d.stop()
        except Exception as exc:
            row['stop_error']=reason(exc)
            row['ok']=False
        row['stop_ms']=milliseconds(stop)
        row['total_ms']=milliseconds(t)
        row['calls']=len(calls)
        print(json.dumps(row,separators=(',',':')),flush=True)
        assert 'stop_error' not in row

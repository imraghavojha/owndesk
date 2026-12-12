"""Race first Chrome keyboard input on a new display. Never repeat a failed paste."""
import asyncio
import json
import sys
import time
from contextlib import AsyncExitStack
from urllib.parse import quote

from bench import first_code, web
from isolation import COLORS, open_probe
from lab import HOME, RESULTS, elapsed, require, run_lab
from runtime import verify_desktop


async def test(lab):
    rev, arm, repeat = sys.argv[2:5]
    failures=0
    t=lab.new("paste")
    async with lab.connect(t) as session:
        await lab.ask(session, """p=browser()
p.set_content("<input autofocus>")
p.bring_to_front()
import json
field=p.locator('input')
field.focus()
p.evaluate('''() => {
 for (const [i,type] of ['keydown','paste','beforeinput','input'].entries())
   addEventListener(type, e=>{
     if(!e.isTrusted || type=='keydown' && e.key!='v')return;
     events[i]+=1;
     if(i==1&&probe==3) observed=e.clipboardData.getData('text/plain').length;
     if(i==probe || (i==1 && probe==3)) {
       let end=performance.now()+lag;
       while(performance.now()<end){}
     }
   },true)
}''')""")
        verify_desktop(lab.release,t,chrome=True)
        lab.observe(t)
        if arm=="A":
            return
        for prior in (False,True):
            if prior:
                await lab.ask(session,"""subprocess.run(['xclip','-selection','clipboard'],input=b'previous',check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)""")
                await asyncio.sleep(.2)
            for probe in (0,1,2,3):
                for delay in (0,220,650):
                    row=dict(revision=rev,arm=arm,repeat=int(repeat),probe=probe,delay=delay,prior=prior,ok=False)
                    result=await lab.ask(session,f"""
field.fill("")
field.focus()
p.evaluate("() => {{window.events=[0,0,0,0]; window.lag={delay}; window.probe={probe}; window.observed=-1}}")
start=time.monotonic()
failed=False
try:
    paste_text('é東京')
except RuntimeError:
    failed=True
paste=int((time.monotonic()-start)*1000)
p.wait_for_timeout({delay}+150)
v=field.input_value()
log(json.dumps([paste,failed,v=='é東京',v=='previous',len(v),*p.evaluate('() => [...events,observed]')]))
""")
                    row.update(zip(("ms","failed","exact","old","length","down","paste","beforeinput","input","seen"),json.loads(result)))
                    if arm=="B":
                        row["timings"]=json.loads((HOME/"conversions").read_text())
                    row["ok"]=row["exact"] and not row["failed"] and row["input"]==row["paste"]==1
                    failures+=int(not row["ok"])
                    with (RESULTS/"first.jsonl").open("a") as out:
                        print(json.dumps(row),file=out)
    lab.stop(t)
    require(not failures,"busy paste lost")


if __name__ == "__main__":
    run_lab(test,"first")

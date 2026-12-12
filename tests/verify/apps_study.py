"""Diagnose Calc coordinate visibility with the installed AT-SPI helper on a pristine sheet."""
import asyncio
import json
import sys

from gui import Driver, inputs
from lab import HOME, RESULTS, require, run_lab
from runtime import verify_desktop


async def test(lab):
    rev, arm, repeat = sys.argv[2:5]
    t=lab.new("coords")
    root=HOME/t
    root.mkdir()
    path, allowed, *_ = inputs("office",742936,root)
    row=dict(revision=rev,arm=arm,repeat=repeat,reads=[])
    async with lab.connect(t) as session:
        driver=Driver(lab,t,session,allowed,"")
        await driver.launch(("libreoffice","--calc",str(path)),path.name)
        verify_desktop(lab.release,t)
        lab.observe(t)
        await asyncio.sleep(1)
        for step in range(2):
            visible=await driver.send("log(ui(max_lines=250))")
            code="""
stage=0
import json, os
from Xlib.display import Display
from Xlib import Xatom
d=Display()
root=d.screen().root
w=d.create_resource_object('window',root.get_full_property(d.get_atom('_NET_ACTIVE_WINDOW'),Xatom.WINDOW).value[0])
pid=w.get_full_property(d.get_atom('_NET_WM_PID'),Xatom.CARDINAL).value[0]
title=windows.__globals__['window_title'](d,w)
origin=root.translate_coords(w,0,0)
stage=1
info=subprocess.check_output(['/usr/bin/python3','-IB',PROBE,str(pid),'1',str(origin.x),str(origin.y),
                              '1280','800','250',title])
stage=2
entries=json.loads(info)
assert type(entries)==list
wanted=['Export Directly as PDF','tool bar "Standard"','table cell "A1"','push button "Save"', 'menu "File"',
        'root pane "ledger.ods', 'frame "ledger.ods', 'Formula Tool Bar']
observed=dict(origin=[origin.x,origin.y],width=w.get_geometry().width,height=w.get_geometry().height)
origins=[]
for label,point,offset in entries:
    if point is None:
        continue
    if offset not in origins:
        origins.append(offset)
    for i,name in enumerate(wanted):
        if name in label:
            observed.setdefault(str(i),[]).append([point,offset])
observed['offsets']=origins[:10]
d.close()
log(json.dumps(observed))
"""
            import textwrap
            code='try:\n'+textwrap.indent(code,'    ')+'''
except Exception as exc:
    log(json.dumps(dict(stage=stage,line=exc.__traceback__.tb_lineno, kind=type(exc).__name__)))
'''
            data=json.loads(await lab.ask(session,code.replace("PROBE", repr(str(lab.release/"mcp/accessibility.py")))))
            if "stage" in data:
                lab.event("failed-read", step=data["stage"],line=data["line"])
            data["filtered"]="Export Directly as PDF" in visible and 'Export Directly as PDF" [visible] (' in visible
            row["reads"].append(data)
            if not step:
                await driver.send("pyautogui.press('esc')")
                await lab.ask(session,"subprocess.run(['wmctrl','-r',':ACTIVE:','-b','remove,maximized_vert,maximized_horz'],check=True)")
                await asyncio.sleep(.3)
                await lab.ask(session,"subprocess.run(['wmctrl','-r',':ACTIVE:','-e','0,70,91,1000,550'],check=True)")
                await asyncio.sleep(.5)
    lab.stop(t)
    with (RESULTS/"apps.jsonl").open("a") as file:
        print(json.dumps(row),file=file)
    require(all(r["filtered"] for r in row["reads"]), "unavailable toolbar coordinates")


if __name__ == "__main__":
    run_lab(test,"coords")

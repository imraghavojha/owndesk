"""Challenge native inputs reported by the blinded pilot, on both installed releases."""
import asyncio
import json
from pathlib import Path
import re
import sys
import time

from gui import Driver, calculator_value, inputs, paste
from lab import runtime, HOME, RESULTS, elapsed, leaves, require, run_lab, until
from runtime import argv, pids, verify_desktop
from tasks import grade


def office_pid(group):
    for pid in pids(group):
        try:
            cmd = argv(pid)
            if cmd and Path(cmd[0]).name == "soffice.bin":
                return pid
        except (FileNotFoundError, ProcessLookupError):
            pass
    return None


async def office(lab, row):
    t = lab.new("import")
    root = HOME / t
    root.mkdir()
    path, allowed, _, items, *_ = inputs("office", 742936, root)
    cells = ["item\tqty\trate\tcost"]
    cells += [f"{k}\t{q}\t{r}\t=B{i}*C{i}" for i, (k,q,r) in enumerate(items,2)]
    cells.append("total\t\t\t=SUM(D2:D9)")
    contents = "\n".join(cells)
    async with lab.connect(t,AGENT_DESKTOP_MAX="4") as s:
        d = Driver(lab,t,s,allowed,"")
        await d.launch(("libreoffice", "--calc", str(path)), path.name)
        verify_desktop(lab.release,t)
        group = lab.observe(t)
        pid = office_pid(group)
        require(pid, "no calc")
        await asyncio.sleep(2)
        limit=[0,1,25,250][row['mask']%4]
        row["limit"]=limit
        if limit:
            tree=await d.send(f"log(ui(max_lines={limit}))")
            row["a1"]='table cell "A1"' in tree
            row["lines"]=len(tree.splitlines())
        else:
            await asyncio.sleep(.8)
        row["phase"] = "paste"
        await d.send(paste(contents))
        row["phase"]="dialog"
        await d.focus("text import",timeout=6)
        if row["mask"]%4 in (0,3):
            tree=await d.send("log(ui(max_lines=250))")
            ok=re.search(r'push button "OK".*?\((\d+), (\d+)\)',tree)
            require(ok and '"Evaluate formulas" [checked]' in tree and '"Tab" [checked]' in tree,"dialog")
        await asyncio.sleep(int(row['delay']))
        row["phase"]="resume"
        def proc():
            main=Path(f"/proc/{pid}")
            if not main.exists():return {"dead":True}
            from collections import Counter
            status=Counter()
            for path in (main/"task").iterdir():
                try:
                    name=(path/"comm").read_text().strip()
                    mode=(path/"status").read_text().split("State:")[1].split()[0]
                    tag=next((x for x in ("soffice","gmain","gdbus","pool","PipeIPC","worker","thread","VCL")
                              if x.lower() in name.lower()),"other")
                    status[tag+"."+mode]+=1
                except FileNotFoundError:
                    pass
            return {"ticks":sum(map(int,(main/"stat").read_text().split()[13:15])), "types":dict(status)}
        row["baseline"]=proc()
        row["samples"]=[]
        await d.key("enter")
        begin=time.monotonic()
        for step in (1,4,9,16,24):
            await asyncio.sleep(max(0,step-(time.monotonic()-begin)))
            windows=await d.send("log(windows())")
            active=windows.splitlines()[0].lower()
            snap=proc()
            snap.update(sec=step, alive=office_pid(group)==pid, matched=path.name in active,
                        focused="[focused]" in active, dialog="text import" in active,
                        recovery="recovery" in windows.lower(), count=len(windows.splitlines()))
            row["samples"].append(snap)
            if not snap["alive"]:break
            if step==1 and snap["matched"] and snap["focused"]:
                await d.key("ctrl","s")
            if step == (4 if row["mask"]&4 else 1):
                snap["before_read"]=path.stat().st_size>2500
                tree=await d.send("log(ui(max_lines=250))")
                snap["timeout"]="timed out" in tree
                snap["sheet"]='table cell "A1"' in tree
            if snap["recovery"] or step>=9:break
        log=(runtime(t)/"apps.log").read_text(errors="replace")
        row["symptoms"]=[key for key in ("SIGSEGV","Segmentation fault","Fatal exception","Signal 11","Signal 6",
                                           "assertion","VCL","Atk","atk","Gtk","clipboard","Aborted","libreoffice")
                         if key in log]
        # Limit evidence to stack module names and offsets from the packaged libraries.
        row["stack"]=re.findall(r'/(lib[a-zA-Z0-9_-]+\.so(?:\.\d+)*)\([^()\n]*?\+(0x[a-f0-9]+)\)',log)[:35]
        row["alive"]=office_pid(group)==pid
        row["saved"]=path.stat().st_size>2500
        lab.event("import-result", alive=int(row["alive"]), saved=int(path.stat().st_size > 2500))
        require(row["alive"] and all(not snap.get("timeout") and not snap.get("recovery") for snap in row["samples"]), "Calc failed")
        require(any(snap.get("sheet") for snap in row["samples"]), "sheet not readable")
        row["phase"]="grade"
        grade.cells(grade.sheet(path),items)
    lab.stop(t)
    grade.cells(grade.sheet(path),items)


async def test(lab):
    rev, arm, repeat = sys.argv[2:5]
    stop = 4*(int(repeat)//2)
    import os
    async def trial(mask):
        row = dict(revision=rev, arm=arm, repeat=int(repeat), mask=mask, delay=int(os.environ["VERIFY_SEED"]),
                   trial="probe", phase="open", success=False)
        start = time.monotonic()
        try:
            await office(lab,row)
            row.update(success=True,phase="done")
        except Exception as exc:
            row["errors"]=[type(e).__name__ for e in leaves(exc)]
        row.update(ms=elapsed(start))
        with (RESULTS/"apps.jsonl").open("a") as f:
            print(json.dumps(row),file=f)
        return row["success"]
    results=await asyncio.gather(*(trial(n) for n in range(stop,stop+4)))
    require(all(results),"native failure")


if __name__ == "__main__":
    run_lab(test, "apps")

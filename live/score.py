"""Verify every published repair against the digest of the patch that was actually graded."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

here=Path(__file__).resolve().parent
def rows(file):
    return [json.loads(s) for s in file.read_text().splitlines()]

runs=(52627462126,52628082981,52628972973)
grades=[r for run in runs for r in rows(here.parent/str(run)/"24.04/grade.jsonl")]
predictions=rows(here/"predictions.jsonl")
index={(g["instance"],g["arm"]):g for g in grades}
assert len(index)==len(grades)==96
assert len(predictions)==64
for name in {p["instance"] for p in predictions}:
    red=index.pop((name,"base"))
    green=index.pop((name,"gold"))
    assert red["parsed"] and red["failures"]==red["target"]>0 and not red["success"]
    assert green["success"] and not green["missing"]
    assert (green["target"],green["prior"])==(red["target"],red["prior"])

pairs={}
for p in predictions:
    name=p["instance"]
    arm=p["round"]+("-search" if p["search"] else "-plain")
    g=index.pop((name,arm))
    assert p["applies"]=="ok" and sha256(p["patch"].encode()).hexdigest()==g["patch_sha256"]
    assert g["parsed"] and not g["missing"]
    assert g["success"]==(g["fixed"]==g["target"] and g["kept"]==g["prior"])
    pairs.setdefault((name,p["round"]),{})[p["search"]]=(g["success"],p["elapsed"]+p["search_seconds"])
assert not index and len(pairs)==32

for k in (False,True):
    solved,times=zip(*(t[k] for t in pairs.values()))
    print("search" if k else "plain",sum(solved),len(times),round(sum(times),3),round(median(times),3))
print("pairs with differing outcomes",sum(t[False][0]!=t[True][0] for t in pairs.values()))
print("pairs faster with search",sum(t[False][1]>t[True][1] for t in pairs.values()))

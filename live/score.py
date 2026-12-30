"""Verify every published repair against the digest of the patch that was actually graded."""
from hashlib import sha256
import json
import sys
from pathlib import Path
from statistics import median

here=Path(__file__).resolve().parent
def rows(file):
    return [json.loads(s) for s in file.read_text().splitlines()]

if sys.argv[1:] == ["probe"]:
    runs=(52640073449,52633716730,52634135599,52634749674)
    variable,source,n="probe","probe.jsonl",32
elif not sys.argv[1:]:
    runs=(52627462126,52628082981,52628972973)
    variable,source,n="search","predictions.jsonl",16
else:
    sys.exit("usage: python3 live/score.py [probe]")
grades=[r for run in runs for r in rows(here.parent/str(run)/"24.04/grade.jsonl")]
predictions=rows(here/source)
index={(g["instance"],g["arm"]):g for g in grades}
assert len(index)==len(grades)==6*n
assert len(predictions)==4*n
for name in {p["instance"] for p in predictions}:
    red=index.pop((name,"base"))
    green=index.pop((name,"gold"))
    assert red["parsed"] and red["failures"]==red["target"]>0 and not red["success"]
    assert green["success"] and not green["missing"]
    assert (green["target"],green["prior"])==(red["target"],red["prior"])

pairs={}
for p in predictions:
    name=p["instance"]
    arm=p["round"]+("-"+variable if p[variable] else "-plain")
    g=index.pop((name,arm))
    assert p["applies"]=="ok" and sha256(p["patch"].encode()).hexdigest()==g["patch_sha256"]
    assert g["parsed"]
    assert g["success"]==(not g["missing"] and g["fixed"]==g["target"] and g["kept"]==g["prior"])
    sec=p.get("search_seconds",0)
    value=g["success"],p["elapsed"]+sec,p.get("final_elapsed",p["elapsed"])+sec,g
    pairs.setdefault((name,p["round"]),{})[p[variable]]=value
assert not index and len(pairs)==2*n

for k in (False,True):
    solved,times,final,records=zip(*(t[k] for t in pairs.values()))
    print(variable if k else "plain",sum(solved),len(times),round(sum(times),3),round(median(times),3))
    print("last attempt",round(sum(final),3),round(median(final),3))
    print({field:sum(g[field] for g in records) for field in ("fixed","target","kept","prior","missing")})
print("pairs with differing outcomes",sum(t[False][0]!=t[True][0] for t in pairs.values()))
print("pairs faster with",variable,sum(t[False][1]>t[True][1] for t in pairs.values()))
print("pairs faster on the final attempt",sum(t[False][2]>t[True][2] for t in pairs.values()))

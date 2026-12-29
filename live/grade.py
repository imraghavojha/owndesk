"""Recheck public, frozen predictions against a failing base and the published repair."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import io, json, os, re, subprocess as sp, sys, tempfile, time
import pyarrow.parquet as pq
import requests
from swebench.harness.constants import MAP_REPO_VERSION_TO_SPECS
from swebench.harness.grading import get_logs_eval, test_passed
from swebench.harness.test_spec.create_scripts import make_eval_script_list

here=Path(__file__).resolve().parent
sources=[
    ("princeton-nlp/SWE-bench_Verified","c104f840cc67f8b6eec6f759ebc8b2693d585d4a",
     "a45b1fe4e2f0c8390b2b2938ac83e92ed5979000856808f3679c07812e9e6dcd"),
    ("SWE-bench/SWE-bench_Multilingual","846e647b9f33c0b51b739d005d13d85493c9af09",
     "92abca7cb527b41a9f66d03a26ce441ff7319e3a49f985998fd56be4bb9b08b2")
]


def dataset(index):
    name,rev,digest=sources[index]
    url=f"https://huggingface.co/datasets/{name}/resolve/{rev}/data/test-00000-of-00001.parquet"
    for t in range(4):
        try:
            r=requests.get(url,timeout=60)
            r.raise_for_status()
            break
        except requests.RequestException:
            if t==3:raise
            time.sleep(4*(t+1))
    assert sha256(r.content).hexdigest()==digest
    return pq.read_table(io.BytesIO(r.content)).to_pylist()


def script(c):
    if c.get("eval_script"):
        body=c["eval_script"]
    else:
        spec=MAP_REPO_VERSION_TO_SPECS[c["repo"]][c["version"]]
        lines=make_eval_script_list(c,spec,"testbed","/testbed",c["base_commit"],c["test_patch"])
        body="\n".join(["#!/bin/bash","set -uxo pipefail",*lines])
    # Refuse to grade a checkout if the hidden tests did not apply.
    assert body.count("git apply -v - <<")==1
    return re.sub(r"(?m)^(git apply -v - <<.*)$",r"\1 || exit 81",body)


def measure(image,c,patch,variant):
    name=c["instance_id"]
    assert re.fullmatch("[0-9a-f]{40}",c["base_commit"])
    prelude="cd /testbed || exit 72\ngit config --global --add safe.directory /testbed\n"
    if patch:
        assert "\nEND_OF_SOLUTION" not in patch
        prelude+="git apply --whitespace=nowarn - <<'END_OF_SOLUTION' || exit 80\n"+patch+"\nEND_OF_SOLUTION\n"
    # In this release of Multilingual, one Cucumber scenario is in the
    # solution diff instead of test_patch. Without it line 70 runs another test.
    if name=="jekyll__jekyll-8771" and variant!="gold":
        scenario=c["patch"].split("\ndiff --git ",1)[0]+"\n"
        assert scenario.startswith("diff --git a/features/incremental_rebuild.feature ")
        assert "+  Scenario: Rebuild when a data file is changed" in scenario
        prelude+="git apply - <<'END_OF_FEATURE' || exit 82\n"+scenario+"END_OF_FEATURE\n"
    if name=="google__gson-1093":
        prelude+='mkdir -p "$HOME/.m2/repository/org/apache/maven/surefire" && cp -r /provider/. "$HOME/.m2/repository/org/apache/maven/surefire/" || exit 83\n'
    body=prelude+script(c)+"\n"
    args=["docker","run","--rm","--pull=never","-i","--network=none","--pids-limit=1536",
          "--security-opt=no-new-privileges","--cap-drop=ALL","--entrypoint=/bin/bash",image,
          "-c","cat >/tmp/evaluate-owndesk && bash /tmp/evaluate-owndesk"]
    if name=="google__gson-1093":
        args[3:3]=["-v",f"{here}/provider:/provider:ro"]
    spec=SimpleNamespace(instance_id=name,repo=c["repo"],version=c["version"])
    start=time.monotonic()
    run=sp.run(args,input=body.encode(),stdout=sp.PIPE,stderr=sp.STDOUT,timeout=840)
    seconds=round(time.monotonic()-start,3)
    text=run.stdout.decode(errors="replace")
    with tempfile.TemporaryDirectory() as d:
        log=Path(d)/"log"
        log.write_text(text)
        status,found=get_logs_eval(spec,log)
    def cases(k):
        values=c[k]
        return json.loads(values) if isinstance(values,str) else values
    target,prior=cases("FAIL_TO_PASS"),cases("PASS_TO_PASS")
    assert target and len(target)==len(set(target))
    def passed(names):
        return sum(test_passed(x,status) for x in names)
    result=dict(instance=name,arm=variant,seconds=seconds,exit=run.returncode,
                parsed=found,observed=dict(Counter(status.values())),
                target=len(target),prior=len(prior),fixed=passed(target),kept=passed(prior),
                failures=sum(status.get(x) in ("FAILED","ERROR") for x in target),
                missing=sum(x not in status for x in target+prior),
                patch_sha256=sha256(patch.encode()).hexdigest())
    result["success"]=found and not result["missing"] and result["fixed"]==len(target) and result["kept"]==len(prior)
    print(json.dumps(result),flush=True)
    if not found or result["missing"] or (variant=="gold" and not result["success"]):
        for line in text.splitlines()[-18:]:
            print("diagnostic",line[:180],file=sys.stderr)
    return result


def main(i):
    probe=sys.argv[2:]==["probe"]
    assert 0<=i<(32 if probe else 16)
    source=here/("probe.jsonl" if probe else "predictions.jsonl")
    rows=[r for line in source.read_text().splitlines() if (r:=json.loads(line))["case"]==i]
    name=rows[0]["instance"]
    assert len(rows)==4 and all(row["instance"]==name for row in rows)
    image=json.loads((here/("probe-pins.json" if probe else "pins.json")).read_text())[name]
    assert re.fullmatch(r"swebench/sweb[.]eval[.]x86_64[.][a-z0-9_.-]+@sha256:[0-9a-f]{64}",image)
    c,=[r for r in dataset(int(i>=(10 if probe else 6))) if r["instance_id"]==name]
    for attempt in range(3):
        if sp.run(["docker","pull","--quiet",image],stdout=sys.stderr).returncode==0:break
        time.sleep(5*(attempt+1))
    else:raise RuntimeError("could not pull evaluation image")
    base=measure(image,c,"","base")
    gold=measure(image,c,c["patch"],"gold")
    for row in rows:
        arm=row.get("round","a")+("-probe" if row.get("probe") else "-search" if row.get("search") else "-plain")
        if row["applies"]=="ok":
            measure(image,c,row["patch"],arm)
        else:
            print(json.dumps(dict(instance=name,arm=arm,success=False,reason=row["applies"])),flush=True)
    assert base["parsed"] and base["failures"] and not base["success"] and gold["success"],"check both controls"


if __name__=="__main__":
    main(int(sys.argv[1]))

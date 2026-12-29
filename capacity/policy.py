"""Compare the exact runner patch with plain parallel Bash and the prior agent-check."""
import hashlib, itertools, json, os, subprocess as sp, time
from nested import root, work, tools, stats, prepare

assert hashlib.sha256((root/"candidate/bin/agent-check").read_bytes()).hexdigest()==(
    "ef7b92e46d2e98b1210da816c3e595941508d7353f7725b4c09ce97bd5c206ca")
# Propagate every check's exit status even when a later child succeeds.
shell="""pids=()
for c; do bash -eo pipefail -c -- "$c" </dev/null >/dev/null & pids+=($!); done
failed=0
for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
exit "$failed"
"""
reference={}

def run(name,t,v,tasks):
    cmd={"bash":["bash","-c",shell,"--"],"prior":[tools/"agent-check"],
         "candidate":[root/"candidate/bin/agent-check"]}[v]
    env=dict(PATH=str(root/"env/bin")+":/usr/bin:/bin",HOME=str(work),LANG="C.UTF-8")
    paths=[]
    for i,task in enumerate(tasks):
        if task in ("repeated","dense","least"):
            cmd.append(f"python -B ../capacity/bursts.py {task} {i}")
            p=work/str(i)
        else:
            output=f"result{i}"
            cmd.append(prepare(task,i,output))
            p=work/(output+(".npy" if task in ("fit","solve") else ""))
        p.unlink(missing_ok=True)
        paths.append(p)
    begin=stats()
    start=time.perf_counter()
    r=sp.run(cmd,env=env,cwd=work,capture_output=True,text=True,timeout=240)
    elapsed=time.perf_counter()-start
    cost=(stats()["usage_usec"]-begin["usage_usec"])/1e6
    assert r.returncode==0, (r.stdout[-1600:],r.stderr[-800:])
    if v!="bash":
        assert sorted(r.stdout.splitlines())==[f"PASS {i+1}" for i in range(len(paths))]
    values=[]
    for p in paths:
        if p.name.isdigit():
            values.append(json.loads(p.read_text()))
        else:
            data=p.read_bytes()
            assert len(data)>5000
            values.append({"sha256":hashlib.sha256(data).hexdigest()})
    hashes=[obj["sha256"] for obj in values]
    print(json.dumps(dict(workload=name,trial=t,variant=v,wall_s=round(elapsed,5),cpu_s=cost,
              outputs=values,exact=reference.setdefault(name,hashes)==hashes)),flush=True)


cases={"fits":["fit"]*4,"solves":["solve"]*2,"batch":["fit","search","image","solve"],
       "small":["repeated","search"],"large":["dense","search"],"least":["least","search"],
       "other":["search","image","search","image"]}
assert int(sp.check_output([tools/"agent-capacity","jobs"]))>=4
for t,order in enumerate(itertools.permutations(["bash","prior","candidate"])):
    for name,tasks in cases.items():
        for v in order:
            run(name,t,v,tasks)

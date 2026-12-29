"""Do shorter OpenBLAS spin waits harm a single process using all cores?"""
import hashlib, json, os, subprocess as sp, sys, time
from pathlib import Path
from nested import stats, root, work, tools

def compute(name,i):
    import numpy as np
    rng=np.random.default_rng(145+i)
    def matrix(x,y):
        return rng.standard_normal((x,y))
    if name in ("dense","repeated"):
        n,count=(1800,3) if name=="dense" else (224,1000)
        a=matrix(n,n)
        b=matrix(n,n)
        start=time.perf_counter()
        for _ in range(count):
            c=a @ b
        elapsed=time.perf_counter()-start
        # Independent check using matrix-vector products.
        v=matrix(n,1)
        np.testing.assert_allclose(c @ v,a @ (b @ v),atol=1e-8,rtol=1e-10)
    elif name=="least":
        a=matrix(6400,270)
        expected=matrix(270,12)
        b=a @ expected
        start=time.perf_counter()
        for _ in range(2):
            c,_,rank,_=np.linalg.lstsq(a,b,rcond=None)
        elapsed=time.perf_counter()-start
        assert rank==a.shape[1]
        np.testing.assert_allclose(c,expected,rtol=1e-11,atol=1e-11)
    else:
        assert name=="spectrum"
        a=matrix(1000,1000)
        a=a+a.T
        start=time.perf_counter()
        values,vecs=np.linalg.eigh(a)
        elapsed=time.perf_counter()-start
        np.testing.assert_allclose((vecs*values) @ vecs.T,a,atol=1e-9,rtol=1e-9)
        c=values
    assert np.isfinite(c).all()
    (work/str(i)).write_text(json.dumps(dict(kernel_s=round(elapsed,6),sha256=hashlib.sha256(c.tobytes()).hexdigest())))

def batch(name,n,trial,policy):
    env=dict(PATH=str(root/"env/bin")+":/usr/bin:/bin",HOME=str(work),LANG="C.UTF-8")
    if policy=="brief": env.update(OPENBLAS_THREAD_TIMEOUT="12")
    for i in range(n):
        (work/str(i)).unlink(missing_ok=True)
    commands=[f"python -B ../capacity/bursts.py {name} {i}" for i in range(n)]
    before=stats()
    start=time.perf_counter()
    p=sp.run([tools/"agent-check","-j",str(n),*commands],env=env,cwd=work,timeout=180,capture_output=True,text=True)
    elapsed=time.perf_counter()-start
    cpu=stats()["usage_usec"]-before["usage_usec"]
    assert p.returncode==0 and sorted(p.stdout.splitlines())==[f"PASS {i+1}" for i in range(n)],(p.stdout,p.stderr)
    outputs=[json.loads((work/str(i)).read_text()) for i in range(n)]
    print(json.dumps(dict(workload=name,agents=n,trial=trial,variant=policy,wall_s=round(elapsed,5),
                          cpu_s=cpu/1e6,outputs=outputs)),flush=True)


if __name__=="__main__":
    if len(sys.argv)>1:
        compute(sys.argv[1],int(sys.argv[2]))
    else:
        for t in range(6):
            for i,name in enumerate(["repeated","dense","least","spectrum"]):
                for n in ([1,4] if t%2==0 else [4,1]):
                    for v in (["default","brief"] if (i+t)%2==0 else ["brief","default"]):
                        batch(name,n,t,v)

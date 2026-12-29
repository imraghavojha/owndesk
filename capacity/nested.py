"""Nested parallelism in one batch of independent checks, inside a measured CPU quota."""
import hashlib, itertools, json, os, shlex, shutil, subprocess, sys, time, warnings
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root / "zlib"
work = root / "work"
tools = root / "focused/bin"


def fit(i, dest):
    import numpy as np
    from sklearn.datasets import load_digits
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold
    from sklearn.preprocessing import StandardScaler
    warnings.simplefilter("error", ConvergenceWarning)
    X, y = load_digits(return_X_y=True)
    fold = StratifiedKFold(n_splits=4, shuffle=True, random_state=42)
    train, test = list(fold.split(X, y))[i]
    scale = StandardScaler().fit(X[train])
    model = LogisticRegression(max_iter=500, tol=1e-7)
    model.fit(scale.transform(X[train]), y[train])
    probs = model.predict_proba(scale.transform(X[test]))
    assert (probs.argmax(axis=1) == y[test]).mean() > .94
    np.save(dest, probs)


def solve(i, dest):
    import numpy as np
    rng = np.random.default_rng(8+i)
    a = rng.standard_normal((2200,2200))
    a += 170*np.identity(len(a))
    true = rng.standard_normal((len(a),16))
    x = np.linalg.solve(a, a@true)
    np.testing.assert_allclose(x,true,atol=1e-10,rtol=1e-10)
    np.save(dest,x)


def prepare(kind, i, path):
    if kind in ("fit","solve"):
        return f"python -B ../capacity/nested.py {kind} {i} {path}.npy"
    if kind == "image":
        # The two example photographs distributed with scikit-learn.
        prog = shutil.which("magick") or shutil.which("convert")
        img = next((root/"env/lib").glob("python*/site-packages/sklearn/datasets/images/" +
                                        ["china.jpg", "flower.jpg"][i%2]))
        return shlex.join([prog, str(img), "-resize", "1800x1200!", "-unsharp", "0x1.2",
                           "-rotate", str(90*i), "-depth", "8", "RGB:"+path])
    if kind == "search":
        return f"git -C ../zlib grep -n -F -e deflate -e inflate -- '*.c' '*.h' > {path}"
    assert kind == "build"
    tree = work / (path+"-src")
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(source, tree, ignore=shutil.ignore_patterns(".git"))
    subprocess.run(["./configure"], cwd=tree, check=True, stdout=subprocess.DEVNULL)
    return (f'cd {tree.name} && make -j"$(nproc)" && make test > run.log && '
            f'test "$(grep -c "test OK" run.log)" = 3 && cp libz.a ../{path}')


def stats():
    group = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::")[1].lstrip("/")
    return {k:int(v) for k,v in (x.split() for x in (group/"cpu.stat").read_text().splitlines())}


def measure(kind, quota, variant, trial, record=False):
    cases = dict(model=["fit"]*4, images=["image"]*4, code=["build"]*4,
                 mixed=["fit","build","image","search"], uneven=["build"]+["search"]*3, systems=["solve"]*4, solo=["solve"]+["search"]*3)
    jobs = int(subprocess.check_output([tools/"agent-capacity", "jobs"]))
    assert jobs == int(quota)//100
    env = dict(PATH=str(root/"env/bin")+":/usr/bin:/bin", HOME=str(work), LANG="C.UTF-8")
    if variant == "single":
        env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    if variant == "blas":
        env.update(OPENBLAS_NUM_THREADS="1")
    if variant in ("sleep","brief"):
        env.update(OPENBLAS_THREAD_TIMEOUT="4" if variant=="sleep" else "12")
    checks = []
    for i, task in enumerate(cases[kind]):
        path = f"out{i}"
        for suffix in ["",".npy"]:
            (work/(path+suffix)).unlink(missing_ok=True)
        checks.append(prepare(task,i,path))
    nproc = int(subprocess.check_output(["nproc"],env=env))
    before = stats()
    start = time.perf_counter()
    result = subprocess.run([tools/"agent-check","-j",str(jobs),*checks], cwd=work, env=env,
                            capture_output=True, text=True, timeout=180)
    wall = time.perf_counter()-start
    after = stats()
    assert result.returncode==0 and sorted(result.stdout.splitlines())==[f"PASS {i+1}" for i in range(4)], (result.stdout,result.stderr)
    outputs = []
    passed = True
    for i,task in enumerate(cases[kind]):
        path = work/(f"out{i}"+(".npy" if task in ("fit","solve") else ""))
        ref = work/f"ref-{task}-{i}"
        data = path.read_bytes()
        assert len(data)>5000
        if task=="image":
            assert len(data)==1800*1200*3
        if not ref.exists():
            shutil.copyfile(path,ref)
        row=dict(task=task,sha256=hashlib.sha256(data).hexdigest())
        if record == "idle":
            row["exact"] = data==ref.read_bytes()
            passed &= row["exact"]
        if task=="fit" and record:
            import numpy as np
            x,y = np.load(ref),np.load(path)
            assert x.shape==y.shape and np.isfinite(y).all()
            row.update(max_delta=float(abs(x-y).max()),
                       mismatches=int(np.count_nonzero(~np.isclose(x,y,atol=1e-7,rtol=1e-6))),
                       labels_changed=int(np.count_nonzero(x.argmax(axis=1)!=y.argmax(axis=1))))
            passed &= row["mismatches"]==row["labels_changed"]==0
        elif task in ("fit","solve"):
            import numpy as np
            x,y = np.load(ref),np.load(path)
            np.testing.assert_allclose(x,y,atol=1e-7,rtol=1e-6)
            if task=="fit":
                np.testing.assert_array_equal(x.argmax(axis=1),y.argmax(axis=1))
        else:
            assert data==ref.read_bytes()
        outputs.append(row)
    print(json.dumps(dict(workload=kind,quota=int(quota),variant=variant,trial=int(trial),jobs=jobs,nproc=nproc,
        wall_s=round(wall,5),cpu_s=round((after["usage_usec"]-before["usage_usec"])/1e6,5),
        throttled=after["nr_throttled"]-before["nr_throttled"],outputs=outputs,passed=passed)))


if __name__!="__main__":
    pass
elif sys.argv[1]=="fit":
    fit(int(sys.argv[2]), sys.argv[3])
elif sys.argv[1]=="solve":
    solve(int(sys.argv[2]), sys.argv[3])
elif sys.argv[1]=="idle":
    for trip,order in enumerate(itertools.permutations(["default","sleep","brief"])):
        for q in ([100,200,400] if trip%2==0 else [400,200,100]):
            for name in ["model","mixed","systems","solo"]:
                for mode in order:
                    print(name,q,mode,trip)
elif sys.argv[1] in ("plan","blas","accuracy"):
    second=sys.argv[1]!="plan"
    tasks=["mixed","model","systems","solo"] if second else ["model","images","code","mixed","uneven"]
    if sys.argv[1]=="accuracy":
        # Set all four numerical references with the ordinary runner.
        tasks=["model","mixed","systems","solo"]
    option="blas" if second else "single"
    for i in range(4):
        for q in ([100,200,400] if i%2==0 else [400,200,100]):
            for j,name in enumerate(tasks):
                for v in (["default",option] if (i+j)%2==0 else [option,"default"]):
                    print(name,q,v,i)
else:
    mode=sys.argv[5] if len(sys.argv)>5 else None
    measure(*sys.argv[1:5],record=mode if mode in ("accuracy","idle") else None)

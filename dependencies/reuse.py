"""Simultaneous cold compiler-cache misses. Preserve independent workspaces and tests."""
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, re, shutil, sys, tempfile, time, threading
from pathlib import Path
from build import cpu, run, stats

project=sys.argv[1]
assert project in ("zlib","fmt","pugixml")
src=Path(project+"-new").resolve()
workers=len(os.sched_getaffinity(0))
assert workers>=2
scenario=sys.argv[2] if len(sys.argv)>2 else "reuse"
stagger = scenario=="stagger"
mixed = scenario=="diverse"
modes=("plain","cache","prime-cache","file-cache") if stagger else ("plain","queue","cache","queue-cache")

if mixed:
    modes=("cache","prime-cache","file-cache","shared-cache")

# This lock only controls scheduling. ccache does all of its normal input checks.
launcher = """#!/bin/sh
set -eu
for arg do
  case "$arg" in
    *.c|*.cc|*.cpp)
      if test -f "$arg"; then
        sum=$(cksum < "$arg")
        exec flock "$LOCK_DIR/${sum%% *}" ccache "$@"
      fi ;;
  esac
done
exec ccache "$@"
"""


def prepare(path,i):
    origin = Path(project+"-old").resolve() if mixed and i%2 else src
    shutil.copytree(origin,path,ignore=shutil.ignore_patterns(".git"))
    if project=="zlib":
        p=path/"test/minigzip.c"
        old="#define BUFLEN      16384"
        assert p.read_text().count(old)==1
        p.write_text(p.read_text().replace(old,f"#define BUFLEN      {8192<<i}"))
    elif project=="pugixml":
        with (path/"tests/test_parse.cpp").open("a") as f:
            f.write('\nTEST(workspace_%d) { xml_document d; CHECK(d.load_string(PUGIXML_TEXT("<v%d/>"))); }\n'%(i,i))
    else:
        with (path/"test/format-test.cc").open("a") as f:
            f.write('\nTEST(workspace, sample_%d) { EXPECT_EQ(fmt::format("{}", %d), "%d"); }\n'%(i,i,i))


def check(path,i,env):
    if project=="zlib":
        tests=run(path,env,"make","test")
        passed=tests.count(b"test OK")
        assert passed==3
        binary=path/"minigzip"
        raw=(path/"zlib.h").read_bytes()*3
        data=run(path,env,binary,"-c",data=raw)
        assert run(path,env,"gzip","-dc",data=data)==raw
        assert run(path,env,binary,"-d",data=data)==raw
    elif project=="pugixml":
        binary=path/"build/pugixml-check"
        tests=run(path,env,binary)
        passed=int(re.search(rb"Success: (\d+) tests passed[.]",tests)[1])
        assert passed==965 or (mixed and i%2 and passed>850)
    else:
        binary=path/"build/bin/format-test"
        tests=run(path,env,binary,"--gtest_color=no")
        assert f"[       OK ] workspace.sample_{i} ".encode() in tests
        passed=int(re.search(rb"\[\s+PASSED\s+\] (\d+) tests?", tests)[1])
        assert passed>100
    return passed,hashlib.sha256(binary.read_bytes()).hexdigest()


def batch(base,mode,warm=False):
    cached="cache" in mode
    queued="queue" in mode
    jobs=workers if queued else 2
    env=dict(HOME=str(base),PATH="/usr/bin:/bin",LC_ALL="C",TZ="UTC")
    cache=base/"cache"
    if cached:
        cache.mkdir(exist_ok=warm)
        env["CCACHE_DIR"]=str(cache)
    start_hits, start_misses = stats(base,env) if warm else (0,0)
    ready = threading.Event()
    leader = mode=="prime-cache"
    tool="ccache"
    if mode in ("file-cache","shared-cache"):
        locks=base/"locks"
        locks.mkdir()
        env["LOCK_DIR"]=str(locks)
        shim=locks/"compile"
        code=launcher
        if mode=="shared-cache":
            code=code.replace('exec flock "$LOCK_DIR/${sum%% *}" ccache "$@"',
                              'exec 9>"$LOCK_DIR/${sum%% *}"\n        flock -n 9 || flock -s 9\n        exec ccache "$@"')
        shim.write_text(code)
        shim.chmod(0o755)
        tool=str(shim)
    trees=[base/f"client{i}" for i in range(4)]
    for i,path in enumerate(trees):
        prepare(path,i)
    def work(i):
        path=trees[i]
        options=env.copy()
        nj=workers if leader and i==0 else jobs
        build=["flock",base] if queued else []
        if project=="zlib":
            run(path,options,"./configure")
            build+=["make",f"-j{nj}",f"CC={tool} gcc" if cached else "CC=gcc"]
        else:
            if cached:
                options.update(CCACHE_BASEDIR=str(path),CMAKE_CXX_COMPILER_LAUNCHER=tool)
            config=["-DPUGIXML_BUILD_TESTS=ON"] if project=="pugixml" else []
            # CMake 4 dropped compatibility with pre-3.5 policy settings.
            if mixed and project=="pugixml" and i%2:
                config.append("-DCMAKE_POLICY_VERSION_MINIMUM=3.5")
            target="pugixml-check" if project=="pugixml" else "format-test"
            run(path,options,"cmake","-S",".","-B","build","-G","Ninja","-DCMAKE_BUILD_TYPE=Release",*config)
            build+=["cmake","--build","build",f"-j{nj}","--target",target]
        if leader and i>0:
            assert ready.wait(300)
        try:
            run(path,options,*build)
        finally:
            if leader and i==0:
                ready.set()
        passed,digest=check(path,i,options)
        return dict(passed=passed,binary=digest,done_s=round(time.perf_counter()-start,4))
    start_cpu=cpu()
    start=time.perf_counter()
    with ThreadPoolExecutor(4) as pool:
        results=list(pool.map(work,range(4)))
    elapsed=time.perf_counter()-start
    used=cpu()-start_cpu
    hits,misses=stats(base,env) if cached else (0,0)
    disk=int(run(base,env,"du","-s","-B1",base).split()[0])
    cache_bytes=int(run(base,env,"du","-s","-B1",cache).split()[0]) if cached else 0
    if mode in ("file-cache","shared-cache"):shutil.rmtree(locks)
    if cached and (not mixed or warm):
        shutil.rmtree(cache)
    for path in trees:shutil.rmtree(path)
    assert len({r["binary"] for r in results})==4
    return dict(project=project,mode=mode,jobs=jobs,wall_s=round(elapsed,4),cpu_s=round(used,4),
                first_s=min(i["done_s"] for i in results),results=results,hits=hits-start_hits,misses=misses-start_misses,
                disk_bytes=disk,cache_bytes=cache_bytes)

with tempfile.TemporaryDirectory() as tmp:
    hashes={}
    counts={}
    def measure(key,trial,warm=False):
        row=batch(Path(tmp),key,warm)
        for i,r in enumerate(row["results"]):
            assert r["passed"]==counts.setdefault(i,r["passed"])
            # Relative paths can change __FILE__ on C++ projects.
            group="relative" if project!="zlib" and "cache" in key else "absolute"
            assert r["binary"]==hashes.setdefault((group,i),r["binary"])
        print(json.dumps(dict(trial=trial,warm=warm,**row)),flush=True)

    if mixed:
        measure("plain",-1)
    for trial,pattern in enumerate(["0132","1203","2310","3021"]):
        for pos in pattern:
            key=modes[int(pos)]
            measure(key,trial)
            if mixed:
                measure(key,trial,True)

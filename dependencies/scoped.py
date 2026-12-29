"""Four checkout and dependency strategies on one pinned T3 Code repository."""
from concurrent.futures import ThreadPoolExecutor
import json, sys, tempfile, time
from pathlib import Path
import worktrees as wt

assert wt.SUITE == "dependencies"
scope = "packages scripts infra patches oxlint-plugin-t3code apps/mobile/deps apps/web/deps .vite-hooks".split()
module = Path("packages/shared/src/orchestrationTiming.ts")
test = module.with_suffix(".test.ts")
added = '''
it("formats a zero duration", () => {
  expect(formatDuration(0)).toBe("0ms");
});
'''
arms = ["full", "scoped", "full-global", "scoped-global"]


def git(path,*args):
    return wt.invoke(path,"git",*args)


def checkout(repo,tree,scoped):
    base=["-c","checkout.workers=0"]
    opts=["--no-checkout"] if scoped else []
    git(repo,*base,"worktree","add","-q","--detach",*opts,tree,"HEAD")
    if scoped:
        git(tree,"sparse-checkout","set","--cone","--sparse-index","--",*scope)
        git(tree,*base,"read-tree","-mu","HEAD")
    assert (tree/module).is_file() and (tree/"docs/README.md").exists() != scoped
    assert not git(tree,"status","--porcelain")


def change(tree,negative):
    path=tree/test
    path.write_text(path.read_text()+added)
    if negative:
        output=tree/"negative.json"
        try:
            wt.invoke(tree/wt.ROOT,*wt.COMMAND,"--maxWorkers=1","--reporter=json","--outputFile="+str(output),
                      str(test.relative_to(wt.ROOT)))
        except RuntimeError:
            result=json.loads(output.read_text())
            failed=[a["title"] for t in result["testResults"] for a in t["assertionResults"] if a["status"]=="failed"]
            assert failed == ["formats a zero duration"],failed
        else:
            raise AssertionError("expected the unfixed test to fail")
        output.unlink()
    source=tree/module
    before=source.read_text()
    assert before.count("durationMs < 0)")==1
    source.write_text(before.replace("durationMs < 0)","durationMs <= 0)"))
    git(tree,"add","--",module,test)
    assert git(tree,"diff","--cached","--name-only").splitlines()==[str(test),str(module)]
    return wt.verify(tree)


def expand(tree,scoped,i):
    # Follow a lead outside the source package while keeping the patch staged.
    if scoped:
        git(tree,"sparse-checkout","add","docs")
    path=tree/"docs/README.md"
    path.write_text(path.read_text()+f"\nDuration check {i}\n")
    git(tree,"add","--","docs/README.md")
    assert not git(tree,"diff","--name-only")
    return git(tree,"write-tree").strip()


def restore(tree,scoped):
    if scoped:
        git(tree,"-c","checkout.workers=0","sparse-checkout","disable")
    assert not git(tree,"diff","--name-only")
    return git(tree,"write-tree").strip()


def measure(source,base):
    repo=base/"source"
    git(base,"clone","--quiet","--no-checkout","--no-hardlinks",source,repo)
    git(repo,"config","extensions.worktreeConfig","true")
    original=git(repo,"rev-parse","HEAD").strip()
    tracked=len(git(repo,"ls-tree","-r","--name-only","HEAD").splitlines())
    ref=None
    trees={}
    plan=[(i,1,-1) for i in range(4)]
    for trial,pattern in enumerate(["0132","1203","2310","3021"]):
        for n in ([1,4] if trial%2==0 else [4,1]):
            plan.extend((int(i),n,trial) for i in pattern)

    with ThreadPoolExecutor(4) as pool:
        for pos,n,trial in plan:
            arm=arms[pos]
            scoped=arm.startswith("scoped")
            store="global" if arm.endswith("global") else "default"
            print(arm,n,trial,file=sys.stderr,flush=True)
            group=[base/f"tree{i}" for i in range(n)]
            def phase(fn):
                cpu=wt.cpu()
                start=time.perf_counter()
                items=list(pool.map(fn,group))
                return items,round(time.perf_counter()-start,4),round(wt.cpu()-cpu,4)
            initial=wt.size(wt.STORE,repo/".git")
            _,ready,cpu0=phase(lambda p:checkout(repo,p,scoped))
            disk=wt.size(wt.STORE,repo/".git",*group)-initial
            entries=[sum(s.startswith("H ") for s in git(p,"ls-files","-t").splitlines()) for p in group]
            assert len(set(entries))==1 and (entries[0] < tracked if scoped else entries[0]==tracked)
            resolved,install,cpu1=phase(lambda p:wt.install(p,store))
            assert len(set(resolved))==(1 if store=="global" else n)
            with_deps=wt.size(wt.STORE,repo/".git",*group)-initial
            outcomes,test_s,cpu2=phase(lambda p:change(p,trial<0))
            if ref is None:
                ref=outcomes[0]
            assert all(item==ref for item in outcomes) and ref[0]==198
            hashes,expand_s,cpu3=phase(lambda p:expand(p,scoped,group.index(p)))
            full,restore_s,cpu4=phase(lambda p:restore(p,scoped))
            assert hashes==full and len(set(hashes))==n
            for i,p in enumerate(group):
                assert trees.setdefault(i,hashes[i])==hashes[i]
                assert len(git(p,"ls-files").splitlines())==tracked
                assert all(s.startswith("H ") for s in git(p,"ls-files","-t").splitlines())
                assert (p/"docs/README.md").read_text().endswith(f"Duration check {i}\n")
                assert git(p,"rev-parse","HEAD").strip()==original
                git(repo,"worktree","remove","--force",p)
            print(json.dumps(dict(mode=arm,trial=trial,agents=n,tracked=tracked,materialized=entries[0],
                  checkout_s=ready,install_s=install,edit_test_s=test_s,expand_s=expand_s,restore_s=restore_s,
                  cpu_s=round(cpu0+cpu1+cpu2+cpu3,4),restore_cpu_s=cpu4,checkout_bytes=disk,with_deps_bytes=with_deps,
                  passed=ref[0],digest=ref[1],staged_trees=hashes,detected_negative=trial<0)),flush=True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=wt.STORE.parent) as tmp:
        measure(Path(sys.argv[1]).resolve(),Path(tmp))

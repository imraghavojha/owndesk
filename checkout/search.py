"""Compare source searches at equal result sets using fresh tracked checkouts."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess as sp
import sys
import tempfile
import time

work = {
    "owndesk": (["bin", "lib", "tests"], ["agent-desktop", "DISPLAY", "XAUTHORITY"]),
    "django": (["django", "tests"], ["prefetch_related_objects", "get_prefetch_queryset", "_prefetch_related_lookups"]),
    "t3code": (["apps/server/src", "packages"], ["AgentScope", "app-t3code", "agentScopeCommand"]),
}
strategies = ["one", "one1", "one2", "serial", "parallel", "group", "group1", "group2"]
env = dict(os.environ, LC_ALL="C")
env.pop("RIPGREP_CONFIG_PATH",None)


def cpu():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return child.ru_utime+child.ru_stime


def commands(path, tag, paths, words):
    terms = words[:1] if tag.startswith("one") else words
    splits = [[w] for w in terms] if tag in ("serial", "parallel") else [terms]
    flags = ["-j"+tag[-1]] if tag[-1].isdigit() else []
    return [(path, ["rg", *flags, "-nHF", "--no-heading", "--color=never",
                    *(part for word in group for part in ("-e",word)), "--", *paths])
            for group in splits]


def run(args):
    return [sp.check_output(cmd, cwd=path, stdin=sp.DEVNULL, timeout=30, env=env)
            for path,cmd in args]


def batch(pool, roots, tag, paths, words):
    groups = [commands(p, tag, paths, words) for p in roots]
    if tag=="parallel":
        groups = [[cmd] for group in groups for cmd in group]
    before=cpu()
    start=time.perf_counter()
    chunks=list(pool.map(run,groups))
    elapsed=time.perf_counter()-start
    used=cpu()-before
    if tag=="parallel":
        chunks=[[b[0] for b in chunks[i:i+len(words)]] for i in range(0,len(chunks),len(words))]
    assert len(chunks)==len(roots)
    return elapsed,used,chunks


def signature(chunks):
    lines=set()
    for raw in chunks:
        assert raw and all(b":" in line for line in raw.split(b"\n") if line)
        lines.update(raw.splitlines())
    return len(lines),hashlib.sha256(b"\n".join(sorted(lines))).hexdigest()


def main(folder):
    paths,words=work[folder.name]
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=12) as pool:
        roots=[Path(tmp)/str(i) for i in range(4)]
        head=sp.check_output(["git","-C",folder,"rev-parse","HEAD"])
        for root in roots:
            sp.run(["git","clone","-q","--no-tags",folder,root],check=True)
            assert sp.check_output(["git","-C",root,"rev-parse","HEAD"])==head
        answers={}
        for n in (1,4):
            for trial in range(-1,len(strategies)):
                order=strategies[trial:]+strategies[:trial] if trial>=0 else ["serial"]+[s for s in strategies if s!="serial"]
                for tag in order:
                    elapsed,used,results=batch(pool,roots[:n],tag,paths,words)
                    key="one" if tag.startswith("one") else "three"
                    if key not in answers:
                        assert tag in ("serial","one")
                        answers[key]=signature(results[0])
                    assert all(signature(chunks)==answers[key] for chunks in results)
                    if trial<0:
                        continue
                    lines,digest=answers[key]
                    print(json.dumps(dict(repo=folder.name, agents=n, term_count=1 if key=="one" else 3,
                        method=tag,trial=trial, wall=round(elapsed,6),cpu=round(used,6),
                        calls=sum(map(len,results)), output_bytes=sum(len(s) for v in results for s in v),
                        lines=lines,sha256=digest,verified=True)),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())

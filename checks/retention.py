"""Replay human-labelled failures without executing text from the logs. Requires Python 3.11+."""
import hashlib, html, json, os, re, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

archive, checker = (Path(s).resolve() for s in sys.argv[1:3])
assert hashlib.sha256(archive.read_bytes()).hexdigest() == "fa2e3d10fc700cfe06b92b286741666a6389b46548356da9f0679c0d89be7fa8"
command = "{ cat original; exit 7; }"
pattern = re.compile(rb"\b(FAIL(ED|URE)?\b|ERROR\b|error:|fatal:|panic:|Traceback\b|not ok\b|AssertionError\b)")


def words(b):
    return re.sub(r"\W", "", html.unescape(b.decode(errors="replace")).lower())


def run(directory, keep):
    before = time.perf_counter()
    code = command + (" 2>&1 | tee full" if keep else "")
    result = subprocess.run([checker,"-j","1",code],cwd=directory,capture_output=True,
                            stdin=subprocess.DEVNULL,timeout=20)
    elapsed = round((time.perf_counter()-before)*1000,3)
    header, _, out = result.stdout.partition(b"\n")
    assert result.returncode==1 and not result.stderr and header.startswith(b"FAIL 1 (exit 7,")
    assert out.endswith(b"\n")
    return out[:-1], elapsed


def check(directory, index, body, target):
    (directory/"original").write_bytes(body)
    order = (True,False) if index%2 else (False,True)
    times = {keep:run(directory,keep) for keep in order}
    tail = times[False][0]
    assert tail==body[-4096:]==times[True][0]
    path = directory/"full"
    assert path.read_bytes()==body
    path.unlink()
    tail3 = b"\n[...]\n"+body[-3072:]
    split = body[:1017]+tail3 if len(body)>4096 else body
    hit = pattern.search(body)
    window = tail
    if hit and hit.start()<len(body)-4096:
        start=max(0,hit.start()-128)
        window=body[start:start+1017]+tail3
    assert len(window)==len(split)==len(tail)
    label = words(target)
    assert label
    return dict(index=index, size=len(body), target=len(label), located=label in words(body),
                tail=label in words(tail), split=label in words(split), window=label in words(window),
                changed=window!=tail, regular_ms=times[False][1], tee_ms=times[True][1])


with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as corpus:
    count = 0
    for name in sorted(corpus.namelist()):
        if not (name.startswith("LogChunks/build-failure-reason/") and name.endswith(".xml")):
            continue
        for case in ET.fromstring(corpus.read(name)):
            path = case.findtext("Log")
            row = check(Path(tmp),count,corpus.read("LogChunks/logs/"+path),case.findtext("Chunk").encode())
            print(json.dumps(row),flush=True)
            count += 1
    assert count==797

#!/usr/bin/env python3
"""Rank search results and show the most relevant line per file, without an index."""
from collections import Counter, defaultdict
import math
import re
import subprocess
import sys

words = re.compile(rb"[a-zA-Z_][a-zA-Z0-9_]{2,}").findall
issue = sys.stdin.buffer.read(16384).strip()
if not issue:
    raise SystemExit("Pass a description on stdin.")
title = set(words(issue.splitlines()[0].lower()))
terms = set(words(issue.lower()))
if not terms:
    raise SystemExit(1)

result = subprocess.run(["rg", "--no-config", "--no-heading", "--color=never", "--no-unicode",
                         "-niw0HF", "-f", "-", "."],
                        input=b"\n".join(sorted(terms)), stdout=subprocess.PIPE)
if result.returncode:
    raise SystemExit(result.returncode)

files = defaultdict(Counter)
lines = []
for line in result.stdout.split(b"\n"):
    if not line:
        continue
    path, result_line = line.split(b"\0", 1)
    path = path.removeprefix(b"./")
    pos, text = result_line.split(b":", 1)
    hits = terms.intersection(words(text.lower()))
    files[path].update(hits)
    lines.append((path, pos, text.strip(), hits))

frequency = Counter(w for counts in files.values() for w in counts)
weight = {w: math.log((len(files)+1)/(n+.5))**2 * (3 if w in title else 1)
          for w,n in frequency.items()}
priors = {}
for path, counts in files.items():
    name = set(words(path.lower()))
    priors[path] = sum(weight[w]*(n/(n+2) + (w in name)) for w,n in counts.items())

best = {}
for path, pos, text, hits in lines:
    score = sum(weight[w] for w in hits)
    if score > best.get(path, (-1,))[0]:
        best[path] = (score, pos, text)
for path in sorted(best, key=lambda p: (-priors[p]-best[p][0], p))[:8]:
    score, pos, text = best[path]
    sys.stdout.buffer.write(path+b":"+pos+b": "+text[:160]+b"\n")

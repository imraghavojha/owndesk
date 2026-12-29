"""Check the saved-file evidence against the original generated receipt."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
from statistics import median
import sys

def check(row):
    rng = random.Random(f"{row['seed']}:mixed:{row['width']}:{row['j']}")
    tag = f"p{rng.randrange(1000000, 9999999)}{row['j']}"
    data = f"Order {tag} - sku{rng.randrange(10000, 99999)} x{rng.randrange(11, 90)}".encode()
    assert row['tag'] == tag and row['task'] == 'mixed'
    assert not row.get('stop_error') and 0 < row['wall'] <= row['total']
    if row.get('error') and row['error'] != 'saved-dispatch':
        assert not row.get('ok')
        return
    assert row['grade']['copies'] == [dict(trusted=True, focused=True, full=True)]
    proof = row['files']['dispatch']
    assert proof['expected'] == hashlib.sha256(data).hexdigest()
    assert row['size'] == proof['bytes'] + bool(proof.get('final_lf'))
    valid = len(data) == proof['bytes'] and proof['observed'] == proof['expected']
    assert valid == bool(row.get('ok')) == ('error' not in row)
    if not valid:
        assert row['size'] == 0 and proof['observed'] == hashlib.sha256(b'').hexdigest()
        assert row['modified'] and row['editor'] and row['had_receipt'] and row['clipboard_intact']

rows = [json.loads(s) for name in sys.argv[1:] for s in Path(name).read_text().splitlines()]
assert rows and len({r['tag'] for r in rows}) == len(rows)
groups = defaultdict(list)
for r in rows:
    check(r)
    groups[r['width'], r['version']].append(r)
for (width, version), group in sorted(groups.items()):
    waves = defaultdict(list)
    for r in group:
        waves[r['seed']].append(r)
    assert all(sorted(r['j'] for r in wave) == list(range(width)) for wave in waves.values())
    good = [r for r in group if r.get('ok')]
    errors = Counter(r['error'] for r in group if 'error' in r)
    print(width, version, len(good), 'of', len(group), 'saved', dict(errors))
    if good:
        taps = [c['ms'] for r in good for c in r['calls'] if c['op'] == 'python.transfer']
        assert len(taps) == len(good)
        print('  median paste and save call ms', round(median(taps), 1))

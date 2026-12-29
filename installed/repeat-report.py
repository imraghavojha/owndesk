"""Regenerate each phrase and compare its byte count and hash with the saved file."""
from hashlib import sha256
from pathlib import Path
from statistics import median
import json
import sys

control, candidate = "771ad8cb3", "77e7b8a56"

def cases(round_id, width, i):
    n = round_id*100 + width*10 + i
    return [('plain', f'Buy six red boxes - ref {n}'),
            ('digits', f'Invoice 888 - $135.55 / {n}'),
            ('sentence', f'Will send coffee, toffee and green tea. Box {n}.'),
            ('control', 'Buy six red boxes for Mary'),
            ('code', f'ACC-000042 / Bill of goods {n}'),
            ('write', 'desk 555 to route 22'),
            ('letters', 'seattle coffee roasters'),
            ('column', '122215558880000')]

def load(paths, count):
    expected = {(v, r, w, i) for v in (control, candidate)
                for r in range(1, count+1) for w in (1, 2, 4) for i in range(w)}
    rows = {}
    for path in paths:
        for line in Path(path).read_text().splitlines():
            row = json.loads(line)
            key = row['version'], row['round'], row['width'], row['j']
            expected.remove(key)
            assert not row.get('error') and not row.get('stop_error')
            checks = row['checks']
            phrases = cases(*key[1:])
            assert len(phrases) == len(checks)
            for c, (kind, value) in zip(checks, phrases):
                assert c['kind'] == kind and 0 < c['input_ms'] <= c['wall_ms'] + .01
                assert c['steps'] == sum(a==b for a,b in zip(value,value[1:]))
                proof = c['files']['expected']
                assert proof['expected'] == sha256(value.encode()).hexdigest()
                assert c['size'] == len(value.encode())
                valid = proof['bytes'] == c['size'] and proof['expected'] == proof['observed']
                assert valid == bool(c.get('ok')) == ('error' not in c)
            rows[key] = checks
    assert not expected
    return rows

def show(rows):
    print('Attempts by build')
    for v in (control,candidate):
        trials = [c for k,b in rows.items() if k[0] == v for c in b]
        print(v, sum(bool(c.get('ok')) for c in trials), 'of', len(trials), 'saved correctly')
    print('Successful pairs: baseline ms, patch ms, paired median time ratio')
    def summarize(label, pairs):
        if pairs:
            a, b = zip(*pairs)
            print(label, len(a), round(median(a), 1), round(median(b), 1),
                  round(median(y/x for x,y in pairs), 3))
    for w in (0,1,2,4):
        full, repeated, normal, alternate = [], [], [], []
        for (v,r,width,i), a in rows.items():
            if v != control or w not in (0, width):
                continue
            b = rows[candidate,r,width,i]
            if all(c.get('ok') for c in a+b):
                full.append(tuple(sum(c['wall_ms'] for c in group) for group in (a,b)))
            for l, m in zip(a,b):
                if l.get('ok') and m.get('ok'):
                    group = alternate if l['kind'] in ('write','letters') else repeated if l['steps'] else normal
                    group.append((l['input_ms'],m['input_ms']))
        print('desktops', w or 'all')
        for label, pairs in [('eight saves',full), ('type_text repeats',repeated), ('type_text no repeats',normal), ('PyAutoGUI repeats',alternate)]:
            summarize(label,pairs)

if __name__ == '__main__':
    show(load(sys.argv[1:] or ['repeat.jsonl'],6))

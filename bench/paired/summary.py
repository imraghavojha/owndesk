"""Report every attempted arm. Pair ratios only compare completed, correct runs."""
from collections import defaultdict
import json
from pathlib import Path
import statistics
import sys

by_group = defaultdict(list)
pairs = defaultdict(dict)
for name in sys.argv[1:]:
    for line in Path(name).read_text().splitlines():
        row = json.loads(line)
        stack, app = row['stack'], row['app']
        by_group[app, stack].append(row)
        pair = pairs[name, app, row['batch']]
        if stack in pair:
            raise ValueError(f"duplicate {stack} in {name}, {app}, batch {row['batch']}")
        pair[stack] = row

fields = ('init_ms', 'focus_ms', 'first_ms', 'completed_ms', 'shot_ms', 'png_bytes')
for key, attempts in sorted(by_group.items()):
    successes = [r for r in attempts if r['correct']]
    print(*key, f'{len(successes)}/{len(attempts)} correct')
    if successes:
        print("  medians on successes", {f: round(statistics.median(r[f] for r in successes), 1)
                                          for f in fields})
    if key[0] == 'click':
        clicks = [i for r in attempts for i in r['inputs']]
        print("  confirmed clicks", sum(i['value'] == str(j)
                                         for r in attempts for j, i in enumerate(r['inputs'], 1)),
              "of", 12 * len(attempts), "planned")
        if clicks:
            print("  median per recorded click", {f: round(statistics.median(i[f] for i in clicks), 1)
                                                  for f in ('ms', 'ack_ms')})
    for row in attempts:
        if not row['correct']:
            print('  failed', row['batch'], row.get('error', 'unknown'))

for app in sorted({key[0] for key in by_group}):
    both = [p for (_, kind, _), p in pairs.items() if kind == app]
    stacks = set().union(*both)
    if stacks <= {'owndesk', 't3os'}:
        a, b = 'owndesk', 't3os'
    elif stacks <= {'openbox', 'xfce'}:
        a, b = 'openbox', 'xfce'
    else:
        raise ValueError('summarize one comparison at a time')
    correct = [p for p in both if set(p) == {a, b} and all(r['correct'] for r in p.values())]
    print(app, f'{len(correct)}/{len(both)} complete successful pairs')
    for field in ('first_ms', 'completed_ms', 'shot_ms'):
        ratios = [p[a][field] / p[b][field] for p in correct]
        if ratios:
            print(' ', field, f'paired median {a}/{b}', round(statistics.median(ratios), 3),
                  a + ' faster', sum(x < 1 for x in ratios), '/', len(ratios))

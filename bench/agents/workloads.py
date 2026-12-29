"""Fixed inputs, independently computed answers, no model or private project data."""
from collections import Counter
import json
import random
import sqlite3
import statistics
import subprocess

READ = """import json, pathlib
events = [json.loads(line) for line in pathlib.Path("events.jsonl").read_text().splitlines()]
"""
SQL = """import sqlite3
db = sqlite3.connect("file:events.db?mode=ro", uri=True)
"""


def analysis(root, seed, full):
    rand = random.Random(seed)
    zones = ["east", "north", "south", "west"]
    rows = [(i, rand.choice(zones), rand.randrange(101)) for i in range(3000)]
    (root / "events.jsonl").write_text("".join(
        json.dumps(dict(id=i, zone=z, score=s)) + "\n" for i, z, s in rows
    ))
    db = sqlite3.connect(root / "events.db")
    db.execute("CREATE TABLE events(id INTEGER PRIMARY KEY, zone TEXT, score INTEGER)")
    db.executemany("INSERT INTO events VALUES(?,?,?)", rows)
    db.commit()
    db.close()

    # Run identical code in each arm. Even the persistent interpreter reopens the inputs.
    scores = [s for _, _, s in rows]
    counts = Counter(z for _, z, s in rows if s > 42)
    totals = [(z, sum(s for _, tag, s in rows if z == tag)) for z in zones]
    yield "access", "import os; print(os.access('.', os.W_OK))", full
    yield "rows", READ + "print(len(events), len({e['id'] for e in events}))", "3000 3000"
    yield "filter", READ + "print(sum(e['score'] > 42 for e in events))", sum(counts.values())
    yield "group", READ + """from collections import Counter
print(sorted(Counter(e['zone'] for e in events if e['score'] > 42).items()))""", sorted(counts.items())
    yield "sqlite", SQL + """print(db.execute(
    'SELECT zone, sum(score) FROM events GROUP BY zone ORDER BY zone'
).fetchall()); db.close()""", totals
    yield "lookup", SQL + "print(db.execute('SELECT score FROM events WHERE id=43').fetchone()[0]); db.close()", scores[43]
    yield "rank", READ + "print(sorted((e['score'] for e in events), reverse=True)[:5])", sorted(scores)[-5:][::-1]
    yield "distinct", READ + "print(sorted({e['zone'] for e in events}))", zones
    yield "quantiles", READ + "import statistics; print(statistics.quantiles(e['score'] for e in events))", statistics.quantiles(scores)
    yield "maximum", SQL + "print(db.execute('SELECT max(score) FROM events').fetchone()[0]); db.close()", max(scores)
    yield "inspect", READ + "print(sorted(events[0]))", ["id", "score", "zone"]
    yield "audit", READ + SQL + """print(sum(e['score'] for e in events),
    db.execute('SELECT sum(score) FROM events').fetchone()[0]); db.close()""", f"{sum(scores)} {sum(scores)}"


SOURCE = """def above(scores, minimum):
    return [score for score in scores if score > minimum]
"""


def coding(root, seed):
    """A small edit cycle with a real failing test and a retained regression test."""
    threshold = random.Random(seed).randrange(10, 100)
    (root / "scores.py").write_text(SOURCE)
    (root / "test_scores.py").write_text(f"""import unittest
from scores import above


class Scores(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(above([{threshold - 1}, {threshold}, {threshold + 1}], {threshold}), [{threshold}, {threshold + 1}])

    def test_empty(self):
        self.assertEqual(above([], 0), [])
""")
    for args in (["init", "-q"], ["add", "."],
                 ["-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Initial"]):
        subprocess.run(["git", *args], cwd=root, check=True, env=dict(
            PATH="/usr/bin:/bin", HOME=str(root.parent), GIT_CONFIG_NOSYSTEM="1"), timeout=10)

    tests = "python3 -B -m unittest -q"
    yield "list", "git ls-files", "scores.py\ntest_scores.py"
    yield "status", "git status --short", ""
    yield "search", "rg -n 'def above' -g '*.py'", "scores.py:1:def above(scores, minimum):"
    yield "read", "sed -n '1,20p' scores.py", SOURCE.strip()
    yield "history", "git log -1 --format=%s -- scores.py", "Initial"
    yield "red", f"{tests} > log 2>&1; test $? = 1 && grep '^FAILED' log && rm log", "FAILED (failures=1)"
    yield "edit", "sed -i 's/score > minimum/score >= minimum/' scores.py", ""
    yield "diff", "git diff --numstat", "1\t1\tscores.py"
    yield "compile", "python3 -m compileall -q . && rm -r __pycache__", ""
    yield "green", f"{tests} > log 2>&1 && tail -n1 log && rm log", "OK"
    yield "whitespace", "git diff --check", ""
    yield "review", "git status --short", "M scores.py"


def verify(root):
    if (root / "scores.py").read_text() != SOURCE.replace(" > ", " >= "):
        raise ValueError("incorrect final source")
    if set(p.name for p in root.iterdir()) != {".git", "test_scores.py", "scores.py"}:
        raise ValueError("unexpected files")

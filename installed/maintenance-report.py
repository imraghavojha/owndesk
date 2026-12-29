"""Check stopped-profile cleanup and login-copy results. Run with python3 -B."""
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def records(name):
    with (HERE / name).open() as src:
        return [json.loads(line) for line in src]


def show(title, rows, fields):
    print(title)
    for field in fields:
        before, after = zip(*[(x[field], y[field]) for x, y in rows])
        ratio = median(b / a for a, b in zip(before, after))
        print(f"  {field:11} {median(before):10.2f} → {median(after):10.2f}  paired ratio {ratio:.3f}")


def pairs(rows, count, key, sides):
    index = {(row["i"], row[key]): row for row in rows}
    assert len(index) == len(rows) == 2 * count
    return [(index[i, sides[0]], index[i, sides[1]]) for i in range(count)]


def main():
    cleanup = records("profile-cleanup.jsonl")
    assert len(cleanup) == 64
    for n in (1, 12):
        for mode in ("dry", "retire"):
            rows = [r for r in cleanup if r["n"] == n and r["mode"] == mode]
            assert len({r["digest"] for r in rows}) == 1
            assert all(0 < r["worst_ms"] <= r["blocked_ms"] <= r["wall_ms"] for r in rows)
            trials = pairs(rows, 8, "side", ("base", "bus/lib"))
            show(f"{mode} {n}", trials, ("wall_ms", "cpu_ms", "worst_ms"))
    copies = pairs(records("profile-copy.jsonl"), 16, "version", ("8df4f559b", "5ba9c7ad4"))
    assert all(x["files"] > y["files"] > 0 and x["bytes"] > y["bytes"] > 0 for x, y in copies)
    show("login copy", copies, ("files", "bytes", "ms", "cpu_ms"))
    before, after = [records(f"profile-start-{v}.jsonl") for v in ("8df4f559b", "5ba9c7ad4")]
    assert [r["n"] for r in before] == [r["n"] for r in after] == [1, 2, 4, 4, 2, 1] * 6
    for n in (1, 2, 4):
        trials = [(x, y) for x, y in zip(before, after) if x["n"] == n]
        assert all(len(r["t"]) == n for trial in trials for r in trial)
        show(f"startup {n}", trials, ("wall", "cpu"))


if __name__ == "__main__":
    main()


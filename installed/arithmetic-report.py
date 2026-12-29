"""Recreate both workloads, grade integer answers and retain failed attempts in time totals."""
import json
from pathlib import Path
from random import Random
from statistics import median

HERE = Path(__file__).resolve().parent


def assignments(seed, count):
    rng = Random(seed)
    for i in range(count):
        a, b = rng.randint(10, 999), rng.randint(10, 999)
        symbol = ("+", "*", "-")[i % 3]
        if symbol == "-" and a < b:
            a, b = b, a
        value = {"+": a + b, "*": a * b, "-": a - b}[symbol]
        yield f"{a}{symbol}{b}", str(value)


def check(filename, seed, count, block, candidate, reread):
    cases = list(assignments(seed, count))
    versions = {"box": candidate, "t3": "d40d76f0d"}
    rows = [json.loads(line) for line in (HERE / filename).read_text().splitlines()]
    order = [(arm, idx) for group in range(count // block)
             for arm in (("box", "t3") if group % 2 == 0 else ("t3", "box"))
             for idx in range(group*block, (group+1)*block)]
    assert [(r["arm"], r["i"]) for r in rows] == order
    by_arm = {arm: {} for arm in versions}
    for r in rows:
        i = r["i"]
        expr, value = cases[i]
        assert (r["seed"], r["version"]) == (seed, versions[r["arm"]])
        assert (r["expression"], r["expected"]) == (expr, value)
        assert 0 < r["finish_ms"] < r["total_ms"] and not r.get("stop_error")
        correct = r.get("observed") == value and (not reread or r.get("settled") == value)
        assert r["ok"] is correct and bool(r.get("error")) is not correct
        by_arm[r["arm"]][i] = r
    print(filename)
    for arm, trials in by_arm.items():
        n = sum(r["ok"] for r in trials.values())
        elapsed = sum(r["total_ms"] for r in trials.values())
        print(arm, f"{n}/{count}", f"{3_600_000*n/elapsed:.1f} correct/h, including checks and stop")
        if reread:
            print("  changed after wait", sum(r.get("settled") != r.get("observed") for r in trials.values()))
        if reread:
            work = sum(r["finish_ms"] + r["stop_ms"] for r in trials.values())
            print(f"  {work/1000:.2f} s and {3_600_000*n/work:.1f} correct/h without second read")
    for name, ids in [("all", list(range(count))),
                      ("distinct", [i for i, (e, _) in enumerate(cases) if len(set(e)) == len(e)]),
                      ("repeated", [i for i, (e, _) in enumerate(cases) if len(set(e)) < len(e)])]:
        if not ids:
            continue
        matched = [i for i in ids if all(b[i]["ok"] for b in by_arm.values())]
        finish = [by_arm["box"][i]["finish_ms"]/by_arm["t3"][i]["finish_ms"] for i in matched]
        print(name, len(ids), "correct", {k: sum(b[i]["ok"] for i in ids) for k, b in by_arm.items()},
              "matched", len(matched), "time ratio", round(median(finish), 3) if finish else None)
        if matched:
            times = {k: median(b[i]["finish_ms"] for i in matched) for k, b in by_arm.items()}
            print("  finish ms", times, "OwnDesk faster on", sum(t < 1 for t in finish))


if __name__ == "__main__":
    check("arithmetic-pilot.jsonl", 37001, 6, 3, "8df4f559b", False)
    check("arithmetic.jsonl", 37371, 60, 5, "0c666bb73", True)


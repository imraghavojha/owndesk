"""Recheck the four interleaved XPS blocks and summarize verified outcomes."""
import json
from pathlib import Path
from statistics import median

from site_fixture import Ticket, digest


def measured(rows):
    for method in ("stock", "py", "keys"):
        subset = [r for r in rows if r["method"] == method]
        for task in ("editor", "form"):
            trials = sorted((r for r in subset if r["task"] == task), key=lambda r: r["seed"])
            assert [r["seed"] for r in trials] == [91, 92, 93, 94]
            for r in trials:
                assert r["release"] == ("4d331a7" if method == "stock" else "7cda3d9")
                assert r["openbox"] == (method != "stock") and r["native_keys"] == (method == "keys")
                assert 0 < r["screen_ms"] <= r["ready_ms"] <= r["input_ms"] <= r["finish_ms"] <= r["total_ms"]
                t = Ticket(r["seed"], task, 1, 0)
                if task == "form":
                    assert r["download"]["count"] == 1
                    assert r["download"]["observed"] == digest(t.csv)
                else:
                    assert r["files"]["draft"]["observed"] == digest(t.item.encode())
                    assert r["files"]["note"]["observed"] == digest((t.item + "\n" + t.qty).encode())
            print(method, task, *(round(median(r[field] for r in trials), 1)
                                   for field in ("screen_ms", "input_ms", "finish_ms", "total_ms")))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions.")
    data = Path(__file__).with_name("evidence") / "xps" / "paired.jsonl"
    rows = [json.loads(line) for line in data.read_text().splitlines()]
    assert len(rows) == 24
    print("method task screen_ms input_ms finish_ms total_ms")
    measured(rows)

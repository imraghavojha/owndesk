"""Recheck interleaved XPS trials, browser checks, and the additional VM probes."""
from pathlib import Path
from statistics import median

from compare import read
from site_fixture import Ticket, digest


def verify(r):
    t = Ticket(r["seed"], r["task"], 1, 0)
    if r["task"] == "form":
        assert r["download"]["count"] == 1
        assert r["download"]["observed"] == digest(t.csv)
    elif r["task"] == "editor":
        assert r["files"]["draft"]["observed"] == digest(t.item.encode())
        assert r["files"]["note"]["observed"] == digest((t.item + "\n" + t.qty).encode())
    else:
        assert r["task"] == "profiles"


def probes(rows, release):
    assert len(rows) == 4
    for r, op in zip(rows, ("switch", "temporary", "wait-editor", "web")):
        assert r["release"] == release and r["openbox"] and r["native_keys"]
        assert 0 < r["screen_ms"] <= r["finish_ms"] <= r["total_ms"]
        assert "python." + op in [call["op"] for call in r["calls"]]
        assert r["task"] == {"switch": "profiles", "wait-editor": "editor"}.get(op, "form")
        verify(r)
    return len(rows)


def measured(rows, release):
    for method in ("stock", "py", "keys"):
        subset = [r for r in rows if r["method"] == method]
        for task in ("editor", "form"):
            trials = sorted((r for r in subset if r["task"] == task), key=lambda r: r["seed"])
            assert [r["seed"] for r in trials] == [91, 92, 93, 94]
            for r in trials:
                assert r["release"] == ("4d331a7" if method == "stock" else release)
                assert r["openbox"] == (method != "stock") and r["native_keys"] == (method == "keys")
                assert 0 < r["screen_ms"] <= r["ready_ms"] <= r["input_ms"] <= r["finish_ms"] <= r["total_ms"]
                verify(r)
            print(method, task, *(round(median(r[field] for r in trials), 1)
                                   for field in ("screen_ms", "input_ms", "finish_ms", "total_ms")))


def verify_order(row):
    ticket = Ticket(row["seed"], row["task"], row.get("n", 1), row["i"])
    assert row["download"]["count"] == row["site"]["downloads"] == 1
    assert row["download"]["observed"] == digest(ticket.csv)
    assert not row["site"]["untrusted"] and not row["site"]["wrong_profile"]
    post, = row["site"]["posts"]
    assert post["action"] == "order" and post["exact"]
    assert 0 < row["ready_ms"] <= row["input_ms"] <= row["finish_ms"]


def browser_checks(path, release):
    batch = read(path / "parallel-orders.jsonl")
    assert len(batch) == 4
    for i, r in enumerate(batch):
        assert (r["release"], r["seed"], r["task"], r["n"], r["i"]) == (release, 18504, "form", 4, i)
        verify_order(r)
    print("Concurrent orders passed", len(batch))

    click_checks(path, release)
    order_checks(path, release)


def click_checks(path, release):
    blocks = read(path / "clicks.jsonl")
    assert [r["block"] for r in blocks] == [0, 1]
    times = {"pointer": [], "locator": []}
    for r in blocks:
        assert r["release"] == release and r["cold_ms"] > 0 and len(r["clicks"]) == 20
        for i, event in enumerate(r["clicks"]):
            mode = "pointer" if (r["block"] + i) % 2 else "locator"
            assert event["count"] == i+1 and event["mode"] == mode and event["ms"] > 0
            times[mode].append(event["ms"])
    for mode, ms in times.items():
        print(mode, "clicks, median and max ms", len(ms), round(median(ms), 1), max(ms))


def order_checks(path, release):
    blocks = read(path / "orders.jsonl")
    assert [r["block"] for r in blocks] == [111, 111, 112, 112]
    for block, task in zip(blocks, ("form", "tools", "tools", "form")):
        assert block["release"] == release and len(block["orders"]) == 5
        for i, row in enumerate(block["orders"]):
            assert (row["seed"], row["task"], row["i"]) == (block["block"], task, i)
            verify_order(row)
    for task in ("form", "tools"):
        rows = [r for block in blocks for r in block["orders"] if r["task"] == task]
        print(task, "first and subsequent median ms",
              *(round(median(r["finish_ms"] for r in rows if bool(r["i"]) == warm), 1)
                for warm in (False, True)))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions.")
    root = Path(__file__).with_name("evidence")
    for name, release, run in (("paired", "7cda3d9", "51915385711"), ("guard", "33eb850", "51916683295"),
                               ("final", "5a5b7d3", "51917635301")):
        data = root / "xps" / (name + ".jsonl")
        rows = read(data)
        assert len(rows) == 24
        print(release, "method task screen_ms input_ms finish_ms total_ms")
        measured(rows, release)
        folders = sorted((root / run).glob("paired-*"))
        assert len(folders) == 6
        assert all(read(folder / "host.jsonl")[0]["harness"].startswith(release) for folder in folders)
        print("Extra VM checks passed", sum(probes(read(folder / "probes.jsonl"), release) for folder in folders))
    print("XPS acceptance checks passed", probes(read(root / "xps/acceptance.jsonl"), "5a5b7d3"))
    browser_checks(root / "xps", "5a5b7d3")

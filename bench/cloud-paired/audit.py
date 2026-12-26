"""Offline evidence checks. A server 'ok' or matching screen color is insufficient."""
import math
from urllib.parse import urlencode

from schedule import cells
from site_fixture import Ticket, digest
from tasks import TASKS

OWN = "78da6b070d661f483a5c88e9487ad74b8fea357c"
T3 = "808d72338a3f6459b57f8f6be5b9ac6f38ce233f"
RC3 = "e34dc636a937afc60cfca2ed12c47369eeb73c3c"
COLD = ("native", "form", "mixed", "unicode", "recovery", "visit")


def verify(ok, reason):
    if not ok:
        raise ValueError(reason)


def positive(x):
    return type(x) in (float, int) and math.isfinite(x) and x > 0


def saved(proof, original):
    data = original.encode()
    verify(proof["expected"] == proof["observed"] == digest(data) and proof["bytes"] == len(data),
           "wrong saved bytes")


def order_fields(ticket, member=False):
    if member:
        return dict(member=ticket.tag, qty=ticket.qty)
    return dict(item=ticket.item, qty=ticket.qty, priority="yes")


def post_digest(fields):
    return digest(urlencode(fields).encode())


def regrade(row):
    """Independent recomputation of every successful terminal file/POST hash."""
    task, n, i = row["task"], row["n"], row["i"]
    ticket = Ticket(row["seed"], "return" if task == "visit" else task, n, i)
    verify(row["tag"] == ticket.tag, "wrong workload")
    verify(positive(row["finish_ms"]) and positive(row["elapsed_ms"]), "missing attempt time")
    verify(abs(row["finish_ms"] - row["admit_ms"] - row["elapsed_ms"]) < 2, "clock mismatch")
    verify(row["ok"] == ("error" not in row), "inconsistent error label")
    if not row["ok"]:
        return
    calls = row["calls"]
    verify([c["op"] for c in calls[:3]] == ["initialize", "notifications/initialized", "tools/list"],
           "no discovery")
    verify(calls[3]["op"] == ("screen_info.private" if row["arm"] == "t3" else "python.private"),
           "wrong adapter")
    verify(not any("error" in c for c in calls), "ignored tool failure")
    verify(0 < row["connect_ms"] <= row["screen_ms"] <= row["elapsed_ms"] <= 90001,
           "clock or budget")
    if task == "idle":
        return
    verify(row["screen_ms"] <= row["ready_ms"] <= row["input_ms"] <= row["elapsed_ms"], "clock order")
    if task in ("native", "unicode", "recovery", "queue"):
        expected = ticket.item
        if task == "unicode":
            expected += " Zürich 東京 Δ ₹ 🙂"
            saved(row["files"]["decoy"], "do not change")
        if task == "recovery":
            verify(row["editor_exit"] and sum(c["op"].endswith(".editor") for c in calls) == 2,
                   "no app restart")
        saved(row["files"]["draft"], expected)
        saved(row["files"]["note"], expected + "\n" + ticket.qty)
        return
    site = row["site"]
    verify(not site["wrong_profile"] and not site["untrusted"], "profile or event mixup")
    if task == "mixed":
        verify(site["hits"] == ["copy"] and "copy" in site["ready"], "copy page")
        saved(row["files"]["dispatch"], ticket.receipt)
        return
    if task in ("form", "tools"):
        proof = row["download"]
        verify(site["downloads"] == proof["count"] == 1 and site["hits"] == ["form", "download"],
               "download count")
        verify(proof["expected"] == proof["observed"] == digest(ticket.csv) and
               proof["bytes"] == len(ticket.csv), "wrong CSV")
        fields = [("order", order_fields(ticket))]
        inputs, required = ["form"], {"form", "receipt"}
    else:
        verify(task in ("return", "visit"), "unexpected task")
        fields = [("join", {"member": ticket.tag})]
        inputs, required = ["start"], {"start", "enrolled"}
        if task == "visit":
            verify(site["hits"] == ["start", "visit"] and isinstance(site["remembered"], bool), "visit")
            stage = "resume" if site["remembered"] else "identify"
            inputs.append(stage)
            required.update({stage, "confirmed"})
            confirm = {"qty": ticket.qty} if site["remembered"] else order_fields(ticket, True)
            fields.append(("confirm", confirm))
    verify(sorted(inputs) == site["first"] and required.issubset(site["ready"]), "missing trusted input")
    verify(site["posts"] == [dict(action=action, exact=True, sha256=post_digest(data))
                             for action, data in fields], "incorrect or repeated POST")


def check_arm(arm, rows, seed, suite):
    verify(rows[0]["event"] == "begin" and rows[-1]["event"] == "end", "partial arm")
    verify(all(r["arm"] == arm and r["seed"] == seed for r in rows), "identity mismatch")
    verify(sum("error" in r for r in rows) == rows[-1]["failures"], "lost failure")
    planned = [(t, n) for task, n in cells(seed, TASKS)
               for t in (("return", "visit") if task == "return" else (task,))]
    for event in ("plan", "batch"):
        verify([(r["task"], r["n"]) for r in rows if r["event"] == event] == planned, "missing " + event)
    trial_count = 0
    for batch in (r for r in rows if r["event"] == "batch"):
        task, n = batch["task"], batch["n"]
        trials = [r for r in rows if r["event"] == "trial" and (r["task"], r["n"]) == (task, n)]
        total = n * (3 if task == "queue" else 1)
        verify(batch["total"] == total and sorted(r["i"] for r in trials) == list(range(total)),
               "incomplete trial group")
        verify(batch["passed"] == sum(r["ok"] for r in trials), "incorrect count")
        verify(batch["wall_ms"] >= max(r["finish_ms"] for r in trials), "invalid batch duration")
        verify(batch["cpu"]["usage_usec"] > 0, "missing CPU")
        if task != "queue":
            displays = [r["display"] for r in trials if "display" in r]
            verify(len(set(displays)) == len(displays), "duplicate display")
        for r in trials:
            regrade(r)
        trial_count += total
    verify(trial_count == sum(r["event"] == "trial" for r in rows), "extra trials")
    if suite != "pilot":
        probe, = [r for r in rows if r["event"] == "admission"]
        if probe["ok"]:
            for i in range(3):
                saved(probe["files"]["editor" + str(i)], Ticket(seed, "admission", 2, i).item)
            saved(probe["files"]["untouched"], Ticket(seed, "admission", 2, 1).item + "x")
            if arm != "t3":
                verify(probe["queued"] and probe["ready_ms"] > probe["release_ms"], "native queue")
    return rows[0]["limits"]


def expand_cpus(value):
    # lscpu may say 0,1 while the kernel renders the same set as 0-1.
    cpus = set()
    for item in value.split(","):
        first, _, last = item.partition("-")
        cpus.update(range(int(first), int(last or first) + 1))
    return cpus


def paired(manifest, job, files, plan):
    from schedule import order
    seed = job["seed"]
    host = files["host"][0]
    verify((host["harness"], host["run"], host["seed"]) == (manifest["head"], manifest["run"], seed),
           "header mismatch")
    verify(host["own"] == OWN and host["t3"] == T3, "wrong pins")
    arms = list(order(seed, plan))
    verify(set(files) == {"host", *arms}, "missing arm")
    verify(next(r["arms"] for r in files["host"] if r["event"] == "order") == arms, "wrong order")
    if host["suite"] != "pilot":
        pins = dict(own=OWN, t3=T3, rc3=RC3, opt=plan.get("candidate"), box=plan.get("candidate"))
        verify([(r["arm"], r["sha"]) for r in files["host"] if r["event"] == "release"] ==
               [(a, pins[a]) for a in arms], "installed revisions")
    limits = [check_arm(a, files[a], seed, host["suite"]) for a in arms]
    verify(all(x == limits[0] and expand_cpus(x["cpuset.cpus.effective"]) == expand_cpus(host["cpus"]) for x in limits),
           "unequal budgets")
    return arms

"""Generate the expanded numerical appendix from verified paired observations."""
import argparse
from collections import Counter, defaultdict
import csv
from io import StringIO

from analyze import COLD, pss, quantile
from audit import regrade, verify
from collect import RAW, ROOT, read

MAIN = {
    "51904649021": ("Original two-arm comparison", ("own", "t3")),
    "51905742806": ("Pause change with both controls", ("own", "t3", "opt")),
    "51906806551": ("Original Openbox plus pause change", ("own", "t3", "box")),
    "51908779387": ("Final Openbox with noninteractive switching plus pause change", ("own", "t3", "box")),
}
NAMES = dict(own="OwnDesk", t3="T3OS", opt="40 ms", box="Openbox + 40 ms")
TABLES = ROOT / "results"


def rows(run, name):
    file = TABLES / run / (name + ".csv")
    if not file.exists():
        if name == "failures":
            return []
        raise FileNotFoundError(file)
    with file.open() as stream:
        return list(csv.DictReader(stream))


def num(x, scale=1, digits=0):
    if x is None or x == "":
        return "—"
    return f"{float(x)/scale:,.{digits}f}"


def pct(x):
    return f"{float(x):+.1f}%"


def span(r, key, scale=1000, digits=2, suffix=""):
    return " / ".join(num(r[f"{key}_p{p}{suffix}"], scale, digits) for p in (50, 95))


def interval(r, prefix=""):
    return f"{pct(r[prefix+'delta_pct'])} [{pct(r[prefix+'low'])}, {pct(r[prefix+'high'])}]"


def table(head, data):
    def line(values):
        return "| " + " | ".join(map(str, values)) + " |"
    return "\n".join([line(head), line(["---"] * len(head)), *(line(d) for d in data)])


def overview(runs=MAIN):
    """Single source for every numerical row of the report's primary table."""
    names = {"51904649021":"Pins", "51905742806":"Pause",
             "51906806551":"Openbox", "51908779387":"Switcher"}
    result = []
    for run in runs:
        main = {r["arm"]:r for r in rows(run,"summary") if r["task"]=="primary" and r["n"]=="all"}
        for arm in MAIN[run][1]:
            r = main[arm]
            label = "Final Openbox" if run == "51908779387" and arm == "box" else NAMES[arm]
            result.append([names[run],label,r["input_ms_n"],r["correct"]+"/"+r["attempts"],
                           span(r,"input_ms"),span(r,"completion_ms"),num(r["tasks_hour"]),
                           num(r["with_stop_hour"]),num(r["cpu_s_per_correct"],1,2)])
    return table(["Round","Build","Inputs","Correct","Input s","Done s","Correct/h","Turnover/h","CPU s/job"],result)


def focus_pairs():
    """Join identical Unicode tickets across the two Openbox grids, keeping both controls."""
    def indexed(run):
        out = {}
        for _, job, files in read(RAW / run):
            order = next(r["arms"] for r in files["host"] if r["event"] == "order")
            for arm in order:
                for r in files[arm]:
                    if r["event"] != "trial" or r["task"] != "unicode":
                        continue
                    regrade(r)
                    k = (job["seed"], r["n"], r["i"], r["tag"], " ".join(order), arm)
                    verify(k not in out, "duplicate switch trial")
                    out[k] = r
        return out

    old, new = indexed("51906806551"), indexed("51908779387")
    verify(old.keys() == new.keys() and len(old) == 6 * 7 * 3, "different switch tickets or orders")
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["seed", "n", "i", "ticket", "order", "arm", "original", "original_last_call",
                     "original_hold_on_failure", "final", "final_last_call", "final_hold_on_failure",
                     "final_verified_input_ms", "final_completion_ms", "final_saved_sha256", "final_decoy_sha256"])
    for key in sorted(old):
        row = list(key)
        for r in (old[key], new[key]):
            ops = [c["op"] for c in r["calls"]]
            if r["ok"]:
                verify(sum(op.endswith(".editor") for op in ops) == 2 and
                       [op.split(".")[-1] for op in ops if op.endswith((".switch", ".check-other"))]
                       == ["switch", "check-other"], "missing editor or switch")
            row.extend([r.get("error", "ok"), ops[-1] if ops else None, r.get("foreground", {}).get("hold")])
        final = new[key]
        files = final.get("files", {})
        row.extend([round(final["admit_ms"] + final["input_ms"], 3) if "input_ms" in final else None,
                    final["finish_ms"] if final["ok"] else None,
                    files.get("note", {}).get("observed"), files.get("decoy", {}).get("observed")])
        writer.writerow(row)
    return output.getvalue()


def section(run):
    title, arms = MAIN[run]
    summary = {(r["task"], r["n"], r["arm"]):r for r in rows(run, "summary")}
    failures = rows(run, "failures")
    parts = [f"## {title}",
             f"[Actions run {run}](https://github.com/imraghavojha/owndesk/actions/runs/{run}) · "
             f"[Hosts]({run}/hosts.csv) · [Per VM]({run}/per-vm.csv) · [All endpoints]({run}/summary.csv) · "
             f"[Effects]({run}/effects.csv) · [Failures]({run}/failures.csv) · "
             f"[Batch history]({run}/inventory.csv) · [Tool stages]({run}/calls.csv) · [Common jobs]({run}/common.csv)"]
    widths = ("1", "2", "4", "all")

    def group(tasks, counts=widths):
        for task in tasks:
            for n in counts:
                for arm in arms:
                    yield summary[(task,n,arm)]

    def timing_row(r):
        return [r["n"], NAMES[r["arm"]], r["input_ms_n"], r["correct"]+"/"+r["attempts"],
                span(r,"input_ms"), span(r,"completion_ms"), span(r,"input_ms",suffix="_all"),
                span(r,"completion_ms",suffix="_all"), num(r["tasks_hour"]), num(r["with_stop_hour"])]

    parts += ["### Cold primary jobs",
              table(["Desks","Arm","Inputs","Correct","Input s","Done s","All input s","All done s",
                     "Correct/h","Turnover/h"], (timing_row(r) for r in group(["primary"]))),
              table(["Desks","Arm","Wall s","CPU s","CPU s/correct","Active cores","PSS MiB",
                     "Private screen s","Stop s"],
                    ([r["n"], NAMES[r["arm"]], num(r["wall_s"],1,1), num(r["cpu_s"],1,1),
                      num(r["cpu_s_per_correct"],1,2),num(r["busy_cores"],1,2),
                      span(r,"pss_mib",1,0),span(r,"private_ms"),span(r,"stop_ms")] for r in group(["primary"]))),
              "### Task outcomes by type",
              table(["Task","Arm","Inputs","Correct","Input s","Done s","Correct/h","Turnover/h"],
                    ([r["task"],NAMES[r["arm"]],r["input_ms_n"],r["correct"]+"/"+r["attempts"],
                      span(r,"input_ms"),span(r,"completion_ms"),num(r["tasks_hour"]),num(r["with_stop_hour"])]
                     for r in group([*COLD,"tools"],["all"])))]
    detail = []
    for arm in arms:
        errors = Counter((r["task"], r["error"]) for r in failures if r["arm"] == arm)
        for task in (*COLD, "return", "tools", "idle", "queue", "admission"):
            fault = [f"{v} × `{code}`" for (t,code),v in sorted(errors.items()) if task == t]
            if fault:
                detail.append([NAMES[arm], task, ", ".join(fault)])
    if detail:
        parts.append(table(["Arm","Phase","All recorded errors"], detail))
    clustered = Counter((r["arm"],r["seed"]) for r in failures if r["error"] == "focus:editor"
                        and r["last_op"] == "launch.editor" and r["editor"] == "True" and r["correct_tag"] == "False")
    if clustered:
        parts.append("After some launches, Mousepad was active at timeout without the requested ticket in its title. "
                     "The counts below include the queue. These observations do not establish a dialog or crash.")
        parts.append(table(["Arm","VM seed","Editor launches missing title"],
                           ([NAMES[a], seed, count] for (a,seed),count in sorted(clustered.items()))))
    probes = rows(run,"admission")
    probes_out = []
    for arm in arms:
        rs = [r for r in probes if r["arm"] == arm]
        good = [r for r in rs if r["ok"] == "True"]
        times = [float(r["verified_ms"]) for r in good]
        probes_out.append([NAMES[arm], f"{len(good)}/{len(rs)}",
                           sum(r["queued"]=="True" for r in rs) if arm!="t3" else "N/A",
                           sum(float(r["verified_ms"]) < float(r["release_ms"]) for r in good),
                           " / ".join(num(quantile(times,p),1000,2) for p in (.5,.95))])
    parts += ["### Enrollment and second transaction",
              f"[Full-cycle rates]({run}/visit-cycle.csv) charge both submissions and both teardowns to the "
              "confirmed second order. Remembered counts include attempts that reached the return page and may "
              "still have failed.",
              table(["Arm","Enrolled","Return page reached","Remembered","Confirmed","Both stops included /h"],
                    ([NAMES[r["arm"]], f'{r["enrolled"]}/{r["attempts"]}',
                      summary["visit","all",r["arm"]]["restart_observed"],summary["visit","all",r["arm"]]["remembered"],
                      r["confirmed"],num(r["with_stop_hour"])] for r in rows(run,"visit-cycle") if r["n"]=="all")),
              "### Common FIFO queue and separate admission probe",
              table(["Slots","Arm","Correct","Admit s","Input s","Done s","Correct/h","CPU s/correct"],
                    ([r["n"],NAMES[r["arm"]],r["correct"]+"/"+r["attempts"],span(r,"admission_ms"),
                      span(r,"input_ms"),span(r,"completion_ms"),num(r["tasks_hour"]),num(r["cpu_s_per_correct"],1,2)]
                     for r in group(["queue"]))),
              f"[Product admission]({run}/admission.csv) holds two active clients and starts releasing one after "
              "a second. The third client must save its own file and the survivor must remain usable.",
              table(["Arm","Probe passed","Queued","Saved before release","Third save s"],probes_out)]
    matched = defaultdict(list)
    for _, _, files in read(RAW/run):
        for n in (1,2,4):
            cases = {a: next(b for b in files[a] if b["event"]=="batch" and b["task"]=="form" and b["n"]==n)
                     for a in arms}
            if all(b["passed"] == n for b in cases.values()):
                for a, b in cases.items():
                    matched[str(n), a].append(b["idle"])

    def idle_row(n,a):
        bare, held = summary["idle",n,a], summary["form",n,a]
        obs = matched[n,a]
        return [n,NAMES[a],span(bare,"idle_pss_mib",1,1),span(bare,"idle_mcpu",1,2),
                span(held,"idle_pss_mib",1,1),span(held,"idle_mcpu",1,2),len(obs),
                num(quantile([pss(t["snapshot"]) for t in obs],.5),1,1),
                num(quantile([t["cpu"]["usage_usec"]/t["ms"] for t in obs],.5),1,2)]

    parts += ["### Idle after connection and form attempts",
              "Bare and form columns include all measured intervals. The last three columns restrict form holds to "
              "VMs where every arm completed every download at that width. Values in those last two columns are medians.",
              table(["Desks","Arm","Bare MiB","Bare mCPU","Form MiB","Form mCPU","Matched VMs","Matched MiB","Matched mCPU"],
                    (idle_row(n,a) for n in widths[:3] for a in arms)),
              "### Paired changes in primary rate",
              table(["Arm","Reference","Faster VMs","Rate change [95% interval]","With stops [95% interval]"],
                    ([NAMES[r["arm"]],NAMES[r["reference"]],r["faster_vms"]+"/"+r["vms"],interval(r),interval(r,"turnover_")]
                     for r in rows(run,"effects") if r["task"]=="primary" and r["n"]=="all"))]
    return "\n\n".join(parts)


GUIDE = """# Numerical appendix

[Report](../REPORT.md) · [Protocol](../PROTOCOL.md) · [Reproduction](../README.md)

Read paired numbers as nearest-rank p50 / p95. Input and completion columns condition on the endpoint being reached. The two “All” columns rank an unreached endpoint after every observed time. A dash means the percentile was never reached. Counts in “Inputs” and “Correct” use the same submitted denominator. Both rates charge failed time. Turnover adds stop time. Each VM contributes 6, 12 and 24 primary jobs at widths 1, 2 and 4 respectively. The overall rate uses total correct divided by total batch wall time.

CPU is the whole account's core seconds. Active cores divide that by elapsed seconds. Idle uses thousandths of one core over eight seconds. Primary PSS is the account sum excluding the replay process at the end of each concurrent batch. Accounts retain their normal service overhead. The queue sampler instead starts at the first finishing job, before its teardown. Memory is a distribution over snapshots. A job can have a verified first effect and fail later. The 'tools' form, enrollment, queue, idle and admission rows are supplementary. A failed enrollment contributes one failed visit, regardless of any saved cookie. The paired intervals resample entire VMs 5,000 times. They describe sensitivity to these few VMs and failures.

[Matched Alt+Tab tickets](focus-pairs.csv) show the original and final outcomes, including both controls. Each row joins the same seed, width, job number, ticket, arm order and arm across different VMs. A true "hold" flag means the second editor was active when the probe ran. The driver samples this flag only on failure. A successful Unicode replay requires both switches, the exact saved document and the untouched second document. The driver uses Alt+Tab twice. It does not exercise the reverse shortcut.

The “Common jobs” CSV conditions each latency comparison on both arms reaching that endpoint on the identical job. Its percentage is the median of per-job changes relative to the reference. This selection never changes the score or the throughput denominator. “Batch history” preserves execution order, terminal process counts, CPU and time for each measured group. The stock review and restart traces are [reported separately](../SUPPLEMENT.md).
"""


def build(runs=MAIN):
    return GUIDE + "\n" + "\n\n".join(section(r) for r in runs) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--overview", action="store_true", help="print the main table in Markdown")
    args = parser.parse_args()
    if args.overview:
        print(overview())
        raise SystemExit(0)
    path = TABLES / "DETAILS.md"
    text = build()
    paired_path = TABLES / "focus-pairs.csv"
    pairs = focus_pairs()
    if args.check:
        if pairs != paired_path.read_text():
            raise SystemExit("Stale results/focus-pairs.csv")
        if text != path.read_text():
            raise SystemExit("Stale results/DETAILS.md")
        if overview() not in (ROOT / "REPORT.md").read_text():
            raise SystemExit("Stale main table in REPORT.md")
    else:
        path.write_text(text)
        paired_path.write_text(pairs)

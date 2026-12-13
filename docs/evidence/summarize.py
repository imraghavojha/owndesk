"""Regenerate comparison.csv from complete public VM records beside this script."""
import csv
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "tests/verify"))
import report

# The underlying reporter also exposes individual process groups and observation windows.
MEASURES = """
whole_mib per_desktop_mib direct_mib direct_per_desktop_mib stack_mib display_mib shared_mib
chrome_mib playwright_mib front_mib worker_mib launcher_mib session_mib native_mib post_whole_mib
processes direct_processes browser_processes front_processes worker_processes shared_processes
cold_ms start_ms connect_ms activation_ms startup_wall_ms warm_ms view_ms ui_ms windows_ms stop_ms disconnect_ms
idle_cpu_s idle_direct_cpu_s idle_schedules idle_launcher_schedules start_cpu_s direct_pre_idle_cpu_s
trace_cpu_s trace_direct_cpu_s trace_schedules teardown_cpu_s handoff_ms release_ms handoff_whole_mib
handoff_direct_mib handoff_idle_cpu_s handoff_idle_direct_cpu_s queue_ms before_activation_ms free_to_ready_ms
slice_peak_mib slice_peak_growth_mib service_peak_mib memory_high_events disk_running_mib disk_after_mib
host_psi_some_us host_psi_full_us host_available_mib host_swap_growth_mib
""".split()


def summarize(paths, control=report.HISTORICAL, measures=MEASURES):
    (_, plan), data = report.collect(paths, control)
    report.require(plan == "compare", "need complete comparison runs")
    hosts = [report.collect([path], control)[1] for path in paths]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("measure desktops workload profile n_per_arm original_p50 candidate_p50 "
                     "original_p95 candidate_p95 original_sd candidate_sd paired_delta_p50 "
                     "hosts_lower hosts_equal hosts_higher").split())
    for name in measures:
        keys = sorted(k for k in data if k[-1] == name)
        report.require(keys, f"missing {name}")
        for key in keys:
            n, mode, returning, _ = key
            a, b = (report.stats(data[key][arm]) for arm in "AB")
            report.require(a[0] == b[0], "unmatched sample sizes")
            # First reduce within each VM, so more actions on one VM cannot outvote another VM.
            deltas = [median(h[key]["B"]) - median(h[key]["A"]) for h in hosts]
            writer.writerow([
                name, n, mode, "returning" if returning else "fresh", a[0],
                *(round(x, 7) for i in (1, 2, 3) for x in (a[i], b[i])),
                round(median(deltas), 7), sum(x < 0 for x in deltas),
                sum(x == 0 for x in deltas), sum(x > 0 for x in deltas),
            ])


if __name__ == "__main__":
    summarize(sorted(ROOT.glob("*.jsonl.gz")))

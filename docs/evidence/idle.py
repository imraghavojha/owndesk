"""Recompute matched four-desktop idle CPU observations from the archived profiles."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
from statistics import median, stdev

ROOT = Path(__file__).resolve().parent / "diagnostics"
A, B = "7235f46", "e1d4635"
RUNS = (48981646149, 48981650322, 48981691515, 48981693887)


def readings(row, mode):
    window = row["idle_windows"][mode]
    second = window["second_minute"]
    if (len(window["input_ms"]) != 4 or min(window["input_ms"]) <= 0
            or min(window["first_minute_s"], second["seconds"]) < 60):
        raise ValueError("Missing acknowledgment or incomplete minute")
    first, last = window["first_minute_cpu_s"], second["cpu_s"]
    result = {name: window[name]["cpu_s"] for name in ("sequential", "later", "synchronized", "settled")}
    result.update(first=first, second=last, combined=first + last,
                  direct_second=second["direct_cpu_s"], app_second=second["live_cpu_s"][mode],
                  launcher_dispatches=second["schedules"]["launcher"],
                  final_mib=sum(second["end_kib"].values()) / 1024)
    return result, int(second["reaper_fired"])


def main():
    orders = Counter()
    samples = defaultdict(list)
    timers = Counter()
    for run in RUNS:
        with gzip.open(ROOT / f"{run}-profile.jsonl.gz") as stream:
            pair = list(map(json.loads, stream))
        order = tuple(row["sha"] for row in pair)
        orders[order] += 1
        if order not in ((A, B), (B, A)):
            raise ValueError("Expected one observation per release")
        for mode in ("native", "chrome"):
            for row in pair:
                data, fired = readings(row, mode)
                timers[mode, row["sha"]] += fired
                for key, value in data.items():
                    samples[mode, key, row["sha"]].append(value)
    if orders[(A, B)] != orders[(B, A)]:
        raise ValueError("Unbalanced orders")
    print("CPU seconds except dispatches and MiB. Sample SD. A = original, B = candidate.")
    print("mode metric n A_p50 B_p50 A_SD B_SD B_lower")
    for mode, key, arm in samples:
        if arm != A:
            continue
        a, b = (samples[mode, key, sha] for sha in (A, B))
        print(mode, key, len(a), *(round(f(g), 6) for f in (median, stdev) for g in (a, b)),
              sum(y < x for x, y in zip(a, b, strict=True)))
    for mode in ("native", "chrome"):
        print(mode, "second minute with reaper, A and B", timers[mode, A], timers[mode, B])


if __name__ == "__main__":
    main()

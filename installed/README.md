# Long browser sessions on OwnDesk

[Run 52478025151](https://github.com/imraghavojha/owndesk/actions/runs/52478025151) used two XFCE desktops on a single Ubuntu 24.04 runner with two cores. Each desktop opened three tabs and downloaded a report. It then placed and verified one local order every 20 seconds for 97 rounds. Both sessions stayed active for 32 minutes, past the default 30-minute idle lease. This comparison uses two OwnDesk revisions and no T3 OS arm.

| Measurement | 3850c0f | f3bfa69 |
|---|---:|---:|
| Completed orders | 194 / 194 | 194 / 194 |
| First and second start, seconds | 3.80 / 3.92 | 11.11 / 3.22 |
| Median order, ms | 520 | 493 |
| 95th percentile order, ms | 556 | 521 |
| CPU through cleanup, seconds | 112.58 | 107.35 |
| Proportional memory after first two orders, MiB | 1,258 | 1,164 |
| Proportional memory after final two orders, MiB | 1,257 | 1,186 |

The newer build ran first. The initial 11.11-second startup included 11.09 seconds in the combined call that opens the browser and populates the tabs. It is one sample. The trace does not locate the delay within that call. Fixed spacing between rounds dominates overall duration. CPU measures active time. The memory figures cover both desktops and their supporting processes.

The [original workflow artifact](endurance-52478025151.jsonl) preserves all timings and checkpoints. At [f3bfa69](https://github.com/imraghavojha/owndesk/tree/f3bfa695a9f2cdaeeb4fb55a71bc8227ce0258a1), pass the path to that file to `python3 -B tests/verify/browser_report.py` to validate the traces and reproduce the statistics. Chrome was 158.0.8127.88.

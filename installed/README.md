# Installed OwnDesk tests

## Long browser sessions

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

## Saving a browser receipt

We copied a generated receipt in Chrome, opened an empty file in Mousepad and sent paste followed immediately by save in a single MCP call. A successful trial required the exact receipt on disk. We checked the trusted copy event and the clipboard before switching applications. The browser page had painted and reported focus before input.

This is a separate Openbox test on one disposable Ubuntu 26.04.1 guest with two virtual CPUs. All arms are OwnDesk. We used the [mixed workload](https://github.com/imraghavojha/owndesk/blob/4edf801628c325c3eadc1f863e0373b7b0e22008/bench/cloud-paired/tasks.py) with a fresh desktop per receipt. The independent grader read the saved file. After a missed save it also checked the editor, its modification marker and clipboard. These diagnostic calls are excluded from the successful call times below.

| Test | Concurrent desktops | Delay after paste | Build | Correct files | Median paste and save call |
|---|---:|---:|---|---:|---:|
| Selection | 4 | 80 ms | 3a9dc2716 | 49/64 | 206.9 ms |
| Selection | 4 | 160 ms | 239f15ad5 | 61/64 | 332.7 ms |
| Selection | 4 | 240 ms | 91b08b777 | 64/64 | 391.7 ms |
| Confirmation | 1 | 80 ms | 3a9dc2716 | 12/12 | 147.9 ms |
| Confirmation | 1 | 240 ms | 0f3b59237 | 12/12 | 309.7 ms |
| Confirmation | 2 | 80 ms | 3a9dc2716 | 24/24 | 156.3 ms |
| Confirmation | 2 | 240 ms | 0f3b59237 | 24/24 | 315.0 ms |
| Confirmation | 4 | 80 ms | 3a9dc2716 | 39/48 | 189.7 ms |
| Confirmation | 4 | 240 ms | 0f3b59237 | 48/48 | 401.6 ms |

Each build ID identifies the guest installation. The control used the worker from [a14b7a0](https://github.com/imraghavojha/owndesk/tree/a14b7a04f036626041e319fdbaa89fc7a5bebde4). The two exploratory variants changed the paste interval only. Build 0f3b59237 used the exact worker in [the patch](https://github.com/imraghavojha/owndesk/commit/4edf801628c325c3eadc1f863e0373b7b0e22008). Only the three recognized paste shortcuts have this wait. The delay is a tradeoff. It adds time even when an editor can handle paste immediately, and a busy recipient may still take longer.

The [selection run](paste-discovery.jsonl) used four blocks of 80, 160, 240, 240, 160 and 80 ms with two waves per step. We resumed at the fourth block after an interrupted connection. The [confirmation](paste-confirm.jsonl) used new receipts in two blocks of 80, 240, 240 and 80 ms with three waves per step at each width. Tasks in a wave share the machine, so they are correlated. We kept all attempts. Every missed save left a zero-byte file, a focused editor containing the unsaved receipt and the correct clipboard.

From this directory run `python3 -B transfer-report.py paste-discovery.jsonl` and `python3 -B transfer-report.py paste-confirm.jsonl` separately to verify the generated receipts, hashes and failure evidence.

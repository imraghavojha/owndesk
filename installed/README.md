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

## Fresh and returning browser profiles

The [first run](https://github.com/imraghavojha/owndesk/actions/runs/52490051016) and [second run](https://github.com/imraghavojha/owndesk/actions/runs/52490057203) used opposite starting orders on fresh runners. Both builds completed 224 of 224 local orders and 56 browser starts. Each start includes three tabs and a download. Each row pools sessions over two runners. Sessions in a concurrent batch share their host.

| Desktops | Profile | Starts per build | Median start, 3850c0f | Median start, a14b7a0 | 95th percentile, 3850c0f | 95th percentile, a14b7a0 |
|---:|---|---:|---:|---:|---:|---:|
| 1 | fresh | 4 | 3.43 s | 2.38 s | 4.20 s | 7.85 s |
| 1 | returning | 4 | 3.32 s | 2.15 s | 3.38 s | 2.23 s |
| 2 | fresh | 8 | 3.43 s | 2.49 s | 3.54 s | 2.65 s |
| 2 | returning | 8 | 3.34 s | 2.19 s | 3.61 s | 2.29 s |
| 4 | fresh | 16 | 3.36 s | 2.64 s | 4.25 s | 2.88 s |
| 4 | returning | 16 | 3.34 s | 2.16 s | 3.37 s | 2.24 s |

The single fresh desktop has only four observations per build. The reported 95th percentile is the maximum. In the candidate-first run the first start took 7.85 s, including 7.83 s inside the combined call to open the tabs. The other three fresh single starts on that build took 2.23–2.50 s. Total CPU through cleanup across the two VMs was 409.70 s on the earlier build and 398.16 s on the newer one. The slow first launch also occurred during the endurance run above. There is too little evidence to attribute it to a specific component.

At [a14b7a0](https://github.com/imraghavojha/owndesk/tree/a14b7a04f036626041e319fdbaa89fc7a5bebde4), give both [original-first](web-52490051016.jsonl) and [candidate-first](web-52490057203.jsonl) files to `python3 -B tests/verify/browser_report.py`. The test validates complete workloads, downloads, foreground interactions, browser and renderer counts, memory, CPU and teardown.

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

## Reconnecting to an editor

The CLI can reuse the token from the supervisor's existing batch lock. It still verifies the full thread ID before returning a desktop. A new mapping still computes its own token.

One disposable Ubuntu 26.04.1 guest ran five blocks of A, B, B, A. For each build in a block, the test opened Mousepad and disconnected before timing 13 new MCP clients. Each client had to see the same document, active window ID and lease inode. At teardown we checked the saved file and removal of the lease. All 260 reconnects passed. The [timing records](reconnect.jsonl) contain no window titles or file contents.

| Median over 130 pairs | [A, e5c7da0](https://github.com/imraghavojha/owndesk/commit/e5c7da052f120a384c33268a23e2f21f0e8fe77e) | [B, b42fc3a](https://github.com/imraghavojha/owndesk/commit/b42fc3a45321dea04a98eb54f630893be9f80a8a) | Median of paired ratios |
|---|---:|---:|---:|
| Connect and read the windows | 130.83 ms | 120.32 ms | 0.928 |
| First tool call | 85.33 ms | 75.53 ms | 0.888 |
| CPU | 136.76 ms | 124.93 ms | 0.912 |

A and B are guest builds e1d85dcd9 and 771ad8cb3. The pairs match the first A to the first B and the second A to the second B within each block, by reconnect index. The indices share the same editor.

## Repeated letters and numbers

Mousepad 0.7.0 reported its window class as `org.xfce.mousepad`. Earlier OwnDesk builds recognized only `mousepad`. [The change](https://github.com/imraghavojha/owndesk/commit/90545a3cc751ea63b9cdc0aa22656c30e8e2dc2a) avoids the 150 ms delay between identical characters in that editor. The test kept the original 5 ms interval for recognized editors.

The same guest ran six rounds. We alternated which build went first and used one, two, then four concurrent desktops per build. Each opened a new file and made eight changes. We replaced the contents and saved after every change. A separate reader checked the bytes after each save. The set deliberately includes repeated digits and double letters. This is a targeted test of typing, separate from the general desktop workload.

| Measurement | Pairs | Before | After |
|---|---:|---:|---:|
| Correct files after each edit | 336 | 336 | 336 |
| Median time for eight saves and checks | 42 | 6.80 s | 2.69 s |
| Median input call, type_text with repeats | 175 | 955 ms | 99 ms |
| Median input call, type_text without repeats | 77 | 83 ms | 85 ms |
| Median input call, PyAutoGUI with repeats | 84 | 545 ms | 172 ms |

Guest build 771ad8cb3 uses b42fc3a and 77e7b8a56 uses 90545a3. After the second round the controller disconnected. We kept both completed rounds and resumed with the third. Run `python3 -B repeat-report.py` in this directory to verify the [672 saved-file hashes](repeat.jsonl), exact input texts and complete pairing. The file check accepts the same optional final newline as the main desktop comparison. The eight-save total sums time from each input call through file verification, excluding launch and cleanup.

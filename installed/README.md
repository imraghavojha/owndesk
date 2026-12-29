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

## Profile cleanup and login copies

On an isolated Ubuntu 26.04.1 guest we used copies of a real Chrome profile generated by a synthetic login. Each tree held 227 entries. Each build ran a dry run and then an actual deletion on its own fresh tree. The old and new cleanup commands selected the same profiles in all 32 pairs, counting dry runs and actual deletions. The guest had two virtual CPUs. A separate process tried to take the shared allocation lock every two milliseconds and released it immediately.

[The change](https://github.com/imraghavojha/owndesk/commit/aa68fe0cadb6153f1694788a6d4aaf8162425a50) opens a connection to the systemd user manager once per sweep. Each profile still gets its own live check under the allocation lock. We also ran a separate functional test in three real desktop sessions. A running desktop kept its profile. The stopped one appeared in the dry run.

| Actual deletions | Median elapsed, before / after | Median CPU, before / after | Median longest lock wait in a run, before / after |
|---|---:|---:|---:|
| 1 profile | 169 / 210 ms | 150 / 207 ms | 29 / 4 ms |
| 12 profiles | 684 / 401 ms | 474 / 390 ms | 33 / 6 ms |

Each row has eight pairs with alternating order. The one-profile job took longer overall. Most of that extra work happened before taking the lock. CPU covers the cleanup command and its subprocesses. It excludes the user manager and lock observer. Lock waits measure contention for the same lock used at launch. They do not measure full startup time.

[Skipping generated GPU caches](https://github.com/imraghavojha/owndesk/commit/5059b4960334c16db515d468e8e74f9b4b121e8f) cut the files copied from one fresh login from 2,103,317 bytes to 988,469 bytes. Each of 16 pairs kept 127 of 137 files. Every remaining file matched byte for byte, including the cookies and local state. The amount saved depends on the profile. Chrome can regenerate caches. Copy time was about 64 ms either way.

Chrome received the synthetic cookie before and after a separate set of desktop starts on both builds. There were 12 pairs per desktop count. Median paired startup ratios were 1.014 at one desktop, 1.092 at two and 0.925 at four. These runs show no consistent startup gain.

Run `python3 -B maintenance-report.py` here to check pairing, selected-profile digests and timing summaries. The [cleanup records](profile-cleanup.jsonl), [copy counters](profile-copy.jsonl) and [before](profile-start-8df4f559b.jsonl) and [after](profile-start-5ba9c7ad4.jsonl) startup records contain no profile contents. Byte comparison and cookie verification happened inside the guest during the test.

## Galculator

We compared [OwnDesk](https://github.com/imraghavojha/owndesk/commit/5059b4960334c16db515d468e8e74f9b4b121e8f) with [T3 OS 0.0.8](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78) on the same Ubuntu 26.04.1 guest. We started a fresh private desktop for each expression. The registered desktop tools launched Galculator 2.1.4, typed the expression, pressed Return and copied the result. The controller verified the foreground process and read the clipboard. It then waited 400 ms, replaced the clipboard with a marker and copied again directly from the app. All 120 first readings matched their second readings.

| Expression | Cases | OwnDesk correct | T3 OS correct |
|---|---:|---:|---:|
| No digit repeated | 13 | 13 | 13 |
| At least one digit repeated | 47 | 47 | 0 |
| Total | 60 | 60 | 13 |

With the same digit on both sides of an operator, the calculator can ignore the second press during its button animation. For example, T3 OS returned 17 for 101 + 70. [OwnDesk tracks the last press of each animated button](https://github.com/imraghavojha/owndesk/commit/d54d45f524010faf2758e54f3cdbdabfbae701a2). This result covers one application with its usual settings and default desktop typing tools. A caller can also type more slowly.

OwnDesk finished first in 7 of the 13 matched successes. Its median paired time ratio was 0.962. The separate medians were 927 ms on OwnDesk and 787 ms on T3 OS. This small sample does not establish a speed advantage. Across all 60 attempts, OwnDesk took 71.60 s and T3 OS took 54.75 s from launch through first verification plus cleanup. The corresponding rates were 3,017 and 855 correct calculations per hour. Including the extra diagnostic read gives 2,168 and 566. No failure was retried or removed.

The [six-pair pilot](arithmetic-pilot.jsonl) happened to repeat digits in every expression. We report it separately. The [confirmation](arithmetic.jsonl) used a new seed, 20 additions, 20 multiplications and 20 subtractions in rotation, with operand order chosen to avoid negative differences. We alternated which desktop went first every five expressions. Both runs used two virtual CPUs. OwnDesk used Openbox at 1280×800 and T3 OS used its default 1440×900 desktop.

Run `python3 -B arithmetic-report.py` here to regenerate expressions and check pairing, answers and timing. The [confirmation driver](arithmetic-trial.py) is archived for the [disposable lab](https://github.com/imraghavojha/owndesk/tree/a1e596b98ec39dca3604cdae6f059442db25e0f9/bench/cloud-paired) with Galculator installed and the two test accounts marked with `.paired-disposable`. It takes the arm, seed, first index and count. For example, the first block used `box 37371 0 5` then `t3 37371 0 5`. The pilot used seed 37001, three cases per block, OwnDesk build 8df4f559b and a single clipboard read. The confirmation used guest build 0c666bb73. The guest build labels identify deterministic test archives.

## Waiting for a new window

These comparisons isolate two OwnDesk changes. The main T3 OS comparison launches asynchronously, so it would miss the cost of waiting for a window.

We launched a new Mousepad document, a second one beside a reminder, a Tk window, a Chrome page, a blank Calc document and Galculator. A successful launch returned the ID of the foreground window that showed the expected title. The editor cases also verified the saved bytes and checked that the reminder stayed untouched. Chrome sometimes returned its window before the page title changed. We checked that the same window acquired the right title. These checks do not establish when a page was ready for input.

All 552 launches passed, including the [12-launch pilot](launch-pilot.jsonl). Each row below compares two builds on one guest with two virtual CPUs and Ubuntu 26.04.1. Values are median paired ratios, with lower values better. The batch clock starts after desktop setup and ends after verification, before teardown. CPU covers the test account over the same interval.

| Candidate and control | Desktops | Pairs of batches | Launch reply | Window active | Batch time | CPU per launch |
|---|---:|---:|---:|---:|---:|---:|
| [Watcher vs polling](launch.jsonl) | 1 | 48 | 1.111 | 1.088 | 1.152 | 1.199 |
| [Worker vs watcher helper](launch-direct.jsonl) | 1 | 60 | 0.828 | 0.848 | 0.887 | 0.779 |
| [Watcher vs polling](launch-wide.jsonl) | 2 and 4 | 36 | 0.981 | 0.990 | 0.881 | 1.022 |
| [Worker vs polling](launch-wide.jsonl) | 2 and 4 | 36 | 0.917 | 0.924 | 0.867 | 0.908 |

The one-desktop runs alternated the first build each round. The concurrent run rotated all three builds over six rounds for each desktop count, using the editor and Tk cases. We took the median client latency inside each batch. The direct worker won all 12 Tk pairs against polling with a reply ratio of 0.491. The two editor cases came in at 1.075 and 1.054. App startup and contention can outweigh the savings from the wait.

The [isolated wait test](map.jsonl) ran with Xvfb and Openbox. A Tk window appeared after a startup delay of 0, 105, 220 or 460 ms beside an unrelated reminder. All 96 checks identified the correct foreground window. Reusing the worker's launcher reduced median wait CPU from 125 to 23 ms, and median time from the window's map event to the reply from 77 to 36 ms. The CPU counter includes the observer and the helper processes it waited for. It excludes Tk and the display server. This experiment isolates the cost of finding a window.

Run `python3 -B launch-report.py` in this directory to verify coverage, grades and timings. The [installed driver](launch-trial.py) ran under the disposable lab account. It takes the zero-based round, desktop count, run label and case. The labels were 74011 through 74014 for pilot, single, concurrent and direct respectively. The guest build IDs map to [polling](https://github.com/imraghavojha/owndesk/commit/a1e596b98ec39dca3604cdae6f059442db25e0f9) (`0c666bb73`), [watcher](https://github.com/imraghavojha/owndesk/commit/b776d0d7453e3a561c7b6439862252ce4f6a8bae) (`9d4841b94`) and [direct worker](https://github.com/imraghavojha/owndesk/commit/4535e2eb5a7711bf7bd5b3e560a866af34d75f20) (`931554b31`). For the [isolated driver](map-trial.py), put those three revisions of `lib/apps.py` in `base`, `watch` and `direct` respectively, then run `xvfb-run -a dbus-run-session -- /usr/bin/python3 -IBu map-trial.py 8 base watch direct`.

## Input in two toolkits

[Input trials](input.jsonl) cover 84 jobs on each of three builds. With no added typing delay, the median paired time through visible receipt of a sentence was 0.426 of the original time. Whole batches through cleanup measured 0.958 and CPU measured 1.220, including cleanup. The faster sentence did not yield a comparable reduction in total work.

From this directory run `python3 -B input-report.py /path/to/owndesk/bench/cloud-paired` with the grader from e1d5076 or later. The build labels correspond to the experiment revisions in the report script.

# How the desktop manager changes agent performance

26 December 2026 · [OwnDesk 1a821ae](https://github.com/imraghavojha/owndesk/commit/1a821ae51c9b42d957623040f80f26475a901fe7) · [T3OS 0.0.6](https://github.com/pingdotgg/t3os/tree/808d72338a3f6459b57f8f6be5b9ac6f38ce233f) · [VM evidence](../bench/cloud-paired/evidence/51922082175) · [XPS evidence](../bench/cloud-paired/evidence/xps-1a821ae)

**OwnDesk finished the six-task mix faster in this test.** It passed 252 of 252 jobs against 232 for T3OS. On the 232 shared successes it finished first 137 times, by a median of 77 ms across all pairs. Excluding every batch with a failure on either side still left 199 identical tasks in 88 batches. Including cleanup, OwnDesk delivered 4,548 correct jobs per hour against 3,834, an 18.6% lead. Before cleanup the rates were 5,455 and 5,103.

**The type of work matters.** T3OS reached a private screen 100 ms sooner on the median paired empty launch. It also finished every successful browser-to-editor transfer sooner. The [XPS comparison](#the-xps-result-is-different) found a browser regression against the previous local release. The case for the manager is stronger for parallel unattended work than for starting one browser on the laptop.

## What the manager reuses

Each Openbox desktop still gets a separate X server, cookie, bus, scratch directory, systemd service and lease. Removing them would let two jobs interfere with each other's input or make it harder to clean up a crashed job. The cost worth removing is starting new helper processes for repeated work.

The [manager](../lib/pool.py) keeps a connection to systemd and forks launcher and cleanup helpers into the verified calling service. It queries live state each time. The [worker factory](../mcp/preload.py) imports dependencies once and forks a fresh Python process per MCP client. The [worker](../mcp/worker.py) checks ownership, display, lease, active jobs and takeover state before using a desktop. The optimized first call moves itself into the matching service and verifies the result. If that path cannot verify placement, the CLI does the full check. Openbox now overlaps private display initialization with setting up browser launchers and chooser defaults. The first text entry after a browser launch checks that focus stayed in the same window tree.

These are on-demand services. No desktop is kept running for the next user. Helpers in the same Linux account share privileges. See [operations and recovery](operations.md#openbox-manager).

## What each round showed

Each row uses a fresh group of six GitHub-hosted Ubuntu 24.04 VMs. Each VM ran both pinned desktop components under separate local users, in balanced order. Both had the same Chrome binary, two cores, 6 GiB memory and no swap. A scripted MCP client drove real windows at widths 1, 2 and 4. Independent checks included file contents, requests, receipts, exact CSV bytes and download counts. The initial manager startup was inside the run. This measures desktop work without model inference, a human viewer, internet services or an OS install. It does not establish production sign-in behavior or the speed of an entire autonomous agent.

A win requires a lower time to verified completion on the same successful task, width, VM and submission index. Negative median differences favor OwnDesk. Rates include shutdown and failed attempts. The queue gives each arrival a new identity and measures three waves of editor tasks, including time waiting for another client to finish and stop. One timeout can dominate a rate. The fully successful batch comparison below removes entire batches that had any failure on either stack.

| OwnDesk build and VM run | Mixed correct, OwnDesk / T3OS out of 252 | Mixed wins / shared successes | Mixed gap | Queue wins / shared successes | Queue gap |
|---|---:|---:|---:|---:|---:|
| [5a5b7d3 before manager](t3os-speed.md) | 251 / 235 | 92 / 234 | +87 ms | 45 / 126 | +189 ms |
| [373442f launcher manager](https://github.com/imraghavojha/owndesk/actions/runs/51920219892) | 251 / 205 | 106 / 204 | −8 ms | 48 / 108 | +52 ms |
| [ebb9fbd worker factory](https://github.com/imraghavojha/owndesk/actions/runs/51920965366) | 249 / 212 | 116 / 210 | −44 ms | 74 / 120 | −102 ms |
| [1a821ae first-call and focus checks](https://github.com/imraghavojha/owndesk/actions/runs/51922082175) | 252 / 232 | 137 / 232 | −77 ms | 79 / 126 | −108 ms |

The pilot had a particularly slow T3OS run on seed 18506 with 49 failures across tasks and probes. For its intact queue batches OwnDesk trailed 9,343 to 10,109 correct jobs per hour. On ebb9fbd that became 9,273 to 9,344. Different VMs can have different performance even with the same quotas. Comparing each candidate against the control on its own VM avoids treating cross-run changes as exact effects of individual commits.

## How robust is the lead?

- **Mixed tasks.** The updated version delivered more correct work per hour on all six hosts. Leaving out each host in turn gave a paired median lead between 56 and 99 ms. Removing Unicode, the largest single advantage, left a 7 ms lead and 100 wins in 195 pairs. That margin changed sign depending on the omitted host. The corresponding fully successful batches delivered 4,363 versus 4,027 correct jobs per hour.
- **Queue.** Both stacks passed 126 of 126. The pooled throughput lead was 12.3%, with a median completion advantage of 108 ms. Throughput split three hosts each. Excluding seed 18506 changes the result to 9,225 versus 9,464 jobs per hour in T3OS's favor. Median paired latency still favored OwnDesk by 26 to 124 ms across all six omissions. The slowest jobs matter too. OwnDesk's queue p95 was 4.43 seconds against 3.90 seconds.
- **Browser jobs.** Across orders, transfers and return visits, OwnDesk won only 30 of 113 shared successes. T3OS led by a median 222 ms. On the 41 fully successful browser batches OwnDesk still delivered 3,145 versus 2,840 correct jobs per hour through cleanup. Batch duration depends on the last job to finish. The separate Playwright test uses a different API on each stack.
- **Lifecycle.** In the mixed workload, the median time to a private screen was 339 versus 214 ms. Median batch stop took 237 versus 155 ms. Median time to the first verified input was much closer at 1,230 versus 1,241 ms. The four-client median completion gap was only 11 ms in OwnDesk's favor.

These are sensitivity checks on this sample. They do not establish a confidence level or predict performance on a particular machine.

## Updated VM results

All six paired jobs were marked failed. The records show zero OwnDesk failures in 504 submissions, including the separate probes. T3OS missed 31 of 504. Its 20 mixed misses comprised six copy checks, five Unicode focus checks, two order inputs, two recovery saves and five return visits. Three of those visits were skipped after failed enrollment. The separate probes had three failed enrollments, six form input misses and two download misses in the keyboard arm of the Playwright comparison. Neither stack had a recorded out-of-memory kill or stop error. Both passed all six admission probes.

The observed launcher ran through the manager on 371 of 378 nonqueue OwnDesk starts. All six VMs passed the worker and launcher placement, separate variables, timeout, replacement and sibling survival checks. They also passed 24 profile, download and window checks after timing. The first wave can use standalone helpers while the manager starts.

| Workload | Correct OwnDesk | Correct T3OS | Correct/h OwnDesk | Correct/h T3OS | OwnDesk faster / both passed | Median paired gap, ms |
|---|---:|---:|---:|---:|---:|---:|
| Six tasks | 252/252 | 232/252 | 4,538 | 2,385 | 137/232 | -77 |
| One active | 36/36 | 29/36 | 3,528 | 1,085 | 19/29 | -127 |
| Two active | 72/72 | 69/72 | 4,217 | 2,754 | 48/69 | -139 |
| Four active | 144/144 | 134/144 | 5,096 | 2,947 | 70/134 | -11 |
| Two saves | 42/42 | 42/42 | 9,649 | 9,143 | 36/42 | -133 |
| Chrome order and CSV | 42/42 | 40/42 | 3,405 | 2,437 | 9/40 | +222 |
| Chrome to editor | 42/42 | 36/42 | 2,602 | 1,723 | 0/36 | +296 |
| Unicode with decoy | 42/42 | 37/42 | 5,929 | 1,299 | 37/37 | -1,743 |
| Editor recovery | 42/42 | 40/42 | 7,119 | 4,492 | 34/40 | -137 |
| Synthetic return visit | 42/42 | 37/42 | 4,321 | 2,058 | 21/37 | -13 |
| Queued editor | 126/126 | 126/126 | 9,671 | 8,614 | 79/126 | -108 |
| Private screen only | 42/42 | 42/42 | 20,138 | 28,172 | 7/42 | +100 |
| Playwright vs keyboard | 42/42 | 34/42 | 2,602 | 1,131 | 3/34 | +1,569 |
| Enrollment | 42/42 | 39/42 | 3,532 | 1,824 | 13/39 | +102 |

These rates include teardown and the time spent on failed attempts. The last two columns use only identical successful submissions. Positive gaps mean OwnDesk took longer. The first four rows summarize the same six tasks. The last four are separate probes. Queue timing includes waiting for a free client worker.

### Where the difference appeared

The table splits **mean** time differences on paired successes into consecutive intervals. Values are OwnDesk minus T3OS in milliseconds. Each row adds up before rounding. This gives a timing breakdown without assigning an exact causal effect to individual code changes. A few slow jobs can move the mean and leave the median nearly unchanged.

| Workload | Wait to start | Start to private screen | Screen to app ready | Ready to verified input | Remaining task | Total |
|---|---:|---:|---:|---:|---:|---:|
| Six tasks | +0 | +150 | -14 | -65 | -207 | -134 |
| One active | +0 | -9 | +30 | -65 | -134 | -177 |
| Four active | +0 | +221 | -55 | -58 | -318 | -211 |
| Two saves | +0 | +131 | -122 | -64 | -63 | -119 |
| Chrome order and CSV | +0 | +142 | +116 | +70 | -58 | +270 |
| Chrome to editor | +0 | +234 | +145 | +69 | +325 | +772 |
| Unicode with decoy | +0 | +135 | -120 | -384 | -1,389 | -1,758 |
| Editor recovery | +0 | +128 | -107 | -66 | -35 | -80 |
| Synthetic return visit | +0 | +140 | +24 | -19 | -52 | +93 |
| Queued editor | -25 | +126 | -161 | -35 | -43 | -139 |
| Playwright vs keyboard | +0 | +148 | +802 | -31 | +153 | +1,072 |

### Throughput on each host

These rates count correct jobs per hour including cleanup. Each row uses the same VM and CPU set for both stacks. A single timeout can change a small sample substantially.

| Seed | Mixed OwnDesk | Mixed T3OS | Queue OwnDesk | Queue T3OS |
|---|---:|---:|---:|---:|
| 18501 | 3,378 | 2,681 | 8,239 | 9,276 |
| 18502 | 6,236 | 2,357 | 13,490 | 11,474 |
| 18503 | 4,859 | 1,840 | 9,681 | 9,042 |
| 18504 | 4,046 | 2,784 | 8,183 | 9,190 |
| 18505 | 4,035 | 2,164 | 8,265 | 8,776 |
| 18506 | 6,061 | 2,778 | 12,749 | 5,943 |

## The XPS result is different

The [first manager trial](../bench/cloud-paired/evidence/xps-ebb9fbd) and [updated trial](../bench/cloud-paired/evidence/xps-1a821ae) each alternated the selected build against 5a5b7d3 on the same laptop. Each test started a new synthetic desktop. The candidate went first on seeds 91 and 93, second on 92 and 94. Both builds used Openbox and native keyboard helpers. Tk was the local editor. The VM lab used Mousepad. This test compares two OwnDesk builds. The XPS host mode named t3os is a local policy and does not supply a T3OS control.

| XPS trial | Correct baseline / candidate | Baseline median | Candidate median | Median paired difference |
|---|---:|---:|---:|---:|
| ebb9fbd editor | 4 / 4 | 2,620 ms | 1,115 ms | −1,505 ms |
| ebb9fbd order and CSV | 4 / 3 | 8,253 ms | 8,722 ms | −500 ms |
| 1a821ae editor | 4 / 4 | 1,031 ms | 1,240 ms | +178 ms |
| 1a821ae order and CSV | 4 / 3 | 5,665 ms | 9,547 ms | +3,882 ms |

Medians use matching successes. The median of the differences can disagree with the difference of the two medians. Both candidates missed the 15-second page-ready deadline on seed 91. The replay aborted before emitting that row. Each archive includes the failure reconstructed from the process error, with no invented timing. All three shared browser successes on 1a821ae took longer than the baseline. With the laptop doing other work, these small samples cannot isolate the cause. They do rule out claiming a demonstrated XPS speedup.

The updated release also passed checks for separate browser profiles, a temporary download, waiting for an editor window and a regular download. In two blocks with a tab switch, the synthetic site recorded all 40 clicks exactly once while visible and focused. Median confirmed latency was 30.3 ms for a pointer click and 103.9 ms for a Playwright locator. The maximums were 95.7 and 322.2 ms. Those measurements start after the browser is open. They cannot explain or rule out the reported Codex login failure.

### Two ways to avoid paying startup costs repeatedly

**Keep the same desktop and browser for related work.** In [four blocks of five orders](../bench/cloud-paired/evidence/xps-1a821ae/orders.jsonl) all 20 server checks and CSV checks passed. With keyboard input, the median first order took 7.84 seconds and the next orders took 0.60 seconds. With Playwright the corresponding medians were 8.36 and 0.61 seconds. First orders include desktop startup and later ones reuse the session. The test used two blocks per input method in opposite order. It measures the whole benefit of reuse, including warmed caches.

**For a disposable task, try a temporary profile.** In a [separate test](../bench/cloud-paired/evidence/xps-1a821ae/storage.jsonl), six pairs alternated fresh regular and temporary Chrome profiles on the same release. Both modes completed all six orders. Temporary won five pairs. Median completion was 5.52 seconds versus 6.40 seconds for regular profiles. The median paired saving was 1.51 seconds. Median screen readiness was 549 ms in both modes. This test changes cache options and initialization as well as storage, so it cannot attribute the gain to disk I/O alone. The later successful replay of seed 91 leaves both earlier misses in the record.

Use `launch("chrome-temp", url, wait=0)` for the tested temporary keyboard path or `browser(temporary=True)` for Playwright. Keep the regular profile for saved sessions. Neither mode clears downloaded files at stop. See [runtime storage limits](operations.md#temporary-browser-profiles).

## Deployment and checks

The XPS selected 1a821ae with Openbox. The rollback points to 5a5b7d3. New clients pick up the selected build. Already-connected clients may remain pinned to their previous release. No orchestrator restart or machine mode change was required. Release verification, all 23 doctor checks and desktop, MCP and cleanup smoke checks passed. The final read-only pool snapshot showed four slots, zero occupied, no waiters and no recent failures.

The [fast CI suite](https://github.com/imraghavojha/owndesk/actions/runs/51922082469) and the [five installed suites](https://github.com/imraghavojha/owndesk/actions/runs/51922091209) passed on the measured revision. The paired lab is separate. It fails a VM job when **either** arm misses any task or an extra check fails. Its individual failures are part of the comparison.

Follow the [replay instructions](../bench/cloud-paired/README.md) to check the raw artifacts, regenerate rates, verify download and editor hashes, and inspect timeout recovery, worker separation and launcher placement. The [launcher pilot](../bench/cloud-paired/evidence/51920219892) and [first worker factory run](../bench/cloud-paired/evidence/51920965366) are included alongside the updated run.

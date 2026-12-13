# First-round OwnDesk verification results

**All ten two-core comparisons completed, with 960 valid samples, no failed samples and no timeouts.** One fresh, idle desktop with MCP attached used 211.5 → 151.8 MiB. Its first correct result took 3,629 → 1,132 ms at p50 and 3,998 → 1,345 ms at p95. The 90% memory stretch goal was missed. Three workload conditions had higher median idle CPU. See [tradeoffs](#tradeoffs-and-variation) and [the measured floor](#measured-idle-floor).

The [installed checks](#correctness-on-the-installed-release) saw no wrong-thread deliveries, lost saved sessions or active evictions on the candidate. Both releases passed the 24 matched, independently graded GUI assignments. The first round used deterministic task drivers. See the [release review](round2.md) for the later live trials.

[Full tables](measurements.md) · [CSV](evidence/comparison.csv) · [How to reproduce](verification.md) · [Failure and experiment log](experiments.md)

## Comparison design

The original was [`7235f46117b46d11222d0162d95fe602c10c90d2`](https://github.com/imraghavojha/owndesk/commit/7235f46117b46d11222d0162d95fe602c10c90d2). The measured candidate was [`50d9aa8aba7aa702f6b5ce653a6f84c5ca6bdd1e`](https://github.com/imraghavojha/owndesk/commit/50d9aa8aba7aa702f6b5ce653a6f84c5ca6bdd1e). Subsequent commits add diagnostics, stricter PDF grading, documentation and evidence. The installed code and the timed workload are identical to the measured candidate.

Ten fresh Ubuntu 24.04 VMs ran both installations in alternating order, five starting with each. The entire disposable user slice had two logical CPUs on distinct cores and a 200% quota. Each service kept its 2,048 MiB high threshold and 2,816 MiB limit. The desktop slice kept its 5 GiB limit. VM memory and CPU models are in the [host table](measurements.md#hosts-and-first-use). These machines had more RAM than many two-core laptops.

The 24 conditions cover three pool sizes, four workloads and two profile states. Each has 20 pool observations per release, with 20, 40 or 80 individual first results at 1, 2 or 4 desktops. Each connected desktop has six warm responses. The 960 samples include 2,240 timed desktop starts, 10,080 warm responses, 80 queue admissions and 80 takeovers. A queue exercise starts one extra desktop. Multiple observations on one VM are correlated. The [CSV](evidence/comparison.csv) includes pooled p50, nearest-rank p95, sample standard deviation, medians of within-VM differences and counts by direction.

Cold time begins before the MCP connection or CLI launch. A correct result is a decoded desktop frame for CLI, an exact empty window list for MCP idle or an observed color change after Unicode input for GTK and Chrome. Starts into larger pools are sequential. The warm actions run concurrently. All samples include at least six seconds of settling after startup followed by eight seconds of idle measurement. For the [method and commands](verification.md#reproduce-the-resource-comparison), see the verification guide.

## Results on two cores

### Settled memory

Median proportional set size in MiB for a whole pool after settling. Each cell shows original → candidate. Direct OwnDesk processes are the front, worker, launcher, session shell and clipboard helper. The full pool also includes X, XFCE, user services and applications. The browser rows include Chrome children and Playwright.

| Desktops | Workload | Fresh | Returning | Direct, fresh | Direct, returning |
| --- | --- | --- | --- | --- | --- |
| 1 | MCP idle | 211.5 → 151.8 | 208.6 → 151.9 | 69.8 → 69.7 | 69.8 → 69.7 |
| 2 | MCP idle | 346.3 → 265.4 | 340.6 → 265.6 | 133.2 → 133.0 | 133.1 → 133.0 |
| 4 | MCP idle | 610.5 → 487.7 | 599.3 → 487.9 | 257.2 → 256.8 | 257.3 → 256.8 |
| 1 | GTK | 232.6 → 169.3 | 229.7 → 169.2 | 73.8 → 69.6 | 73.8 → 69.6 |
| 2 | GTK | 385.2 → 297.3 | 379.4 → 297.4 | 141.0 → 132.8 | 141.0 → 132.8 |
| 4 | GTK | 684.5 → 548.0 | 673.2 → 547.9 | 272.8 → 256.5 | 272.9 → 256.6 |
| 1 | Chrome | 751.7 → 677.0 | 719.2 → 646.2 | 85.2 → 81.4 | 85.3 → 81.4 |
| 2 | Chrome | 1,152.3 → 1,038.1 | 1,099.9 → 991.1 | 163.5 → 156.0 | 163.5 → 156.0 |
| 4 | Chrome | 1,930.8 → 1,744.1 | 1,839.2 → 1,666.4 | 317.1 → 302.2 | 317.2 → 302.2 |

### One desktop

Times to the first correct result and each warm response in milliseconds, p50/p95. Idle is the median CPU time in an eight-second observation. The fixed trace measures six checked actions, text reads and a requested frame. CPU is in seconds for the whole workload except for the last column, which estimates direct OwnDesk CPU from live threads and waited-for children.

| Workload | Profile | First result | Warm action | Idle CPU | Trace CPU | Direct trace CPU |
| --- | --- | --- | --- | --- | --- | --- |
| MCP idle | Fresh | 3,629/3,998 → 1,132/1,345 | 30/39 → 20/25 | 0.00487 → 0.00334 | 0.258 → 0.171 | 0.223 → 0.149 |
| MCP idle | Returning | 3,187/3,581 → 1,076/1,274 | 30/40 → 20/25 | 0.00507 → 0.00320 | 0.257 → 0.168 | 0.214 → 0.149 |
| GTK | Fresh | 4,283/4,709 → 1,753/1,998 | 136/144 → 122/127 | 0.01128 → 0.00972 | 0.437 → 0.304 | 0.351 → 0.250 |
| GTK | Returning | 3,860/4,286 → 1,760/1,911 | 136/144 → 122/126 | 0.01097 → 0.00965 | 0.445 → 0.306 | 0.355 → 0.251 |
| Chrome | Fresh | 5,877/11,458 → 3,086/9,529 | 136/144 → 122/127 | 0.03727 → 0.03494 | 0.542 → 0.390 | 0.395 → 0.277 |
| Chrome | Returning | 5,324/5,936 → 2,925/3,264 | 136/144 → 122/126 | 0.03399 → 0.03304 | 0.544 → 0.389 | 0.395 → 0.281 |

Other measured operations on fresh profiles include native shutdown at 248/259 → 196/204 ms, starting takeover at 327/380 → 327/369 ms, release to a checked window list at 94/113 → 79/89 ms and a queued third desktop at 8,244/8,501 → 985/1,125 ms. The queue includes disconnecting and stopping one of two busy desktops.

### Measured idle floor

| Desktops | Original MCP idle | Stretch budget | CLI only | Six X/XFCE processes | Python fronts | Workers |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 211.5 | 21.1 | 91.2 | 69.6 | 40.8 | 20.1 |
| 2 | 346.3 | 34.6 | 150.2 | 115.3 | 79.6 | 36.2 |
| 4 | 610.5 | 61.1 | 265.3 | 205.0 | 155.7 | 67.8 |

All numbers above are median MiB on fresh profiles. The stretch budget is one tenth of original idle PSS. The CLI-only column is a separate measurement with no connected MCP client. The remaining three columns show parts of a candidate with MCP connected. These measurements overlap.

**The 90% reduction was out of reach on this stack.** TigerVNC, xfce4-session, xfwm4, xfsettingsd, xfce4-panel and xfdesktop alone exceeded the budget at every tested count. Each attached front also holds the live Python MCP SDK. [Repeated trials](experiments.md#additional-trials-on-the-remaining-memory-cost) changed Python allocation, code location metadata, Pydantic plugin discovery and glibc memory reclamation individually. None moved the front far from 41 MiB. The measured floor applies to these versions and settings. Actual memory use depends on which pages the processes can share.

The largest saving came from letting a short-lived GTK process select the display visuals so the session manager no longer retained most of Mesa and LLVM. The private AT-SPI2 bus starts explicitly, avoiding a legacy two-second registration wait. New profiles initialize window manager defaults together, and XFCE activates Thunar on demand. The launcher stopped polling, the CLI makes fewer subprocess calls, and queued starts can wake on teardown. [Profiles and rejected trials](experiments.md#where-the-time-and-memory-went) cover the remaining costs. Display resolution, profile retention, lease duration and the readiness delay for first browser input are unchanged.

## Tradeoffs and variation

- **Memory and CPU during work.** On every VM, the candidate's median whole-pool PSS, startup CPU and teardown CPU were lower in all 24 conditions. Both whole-pool and direct CPU for the fixed trace were lower in all 18 connected conditions on every VM. For one fresh idle desktop the within-VM median savings ranged from 58.90 to 60.48 MiB. Across all 20 samples per arm, PSS SD was 0.68 → 0.55 MiB and first-result SD was 162 → 131 ms.
- **Idle CPU.** Direct OwnDesk CPU was lower in all 24 conditions on each VM. Whole-pool median CPU fell in 21. In the first eight-second window, four GTK desktops used 0.01731 → 0.01974 s fresh and 0.01703 → 0.01936 s returning. Nine and seven of ten VMs respectively had higher medians. [Timed cursor checks](experiments.md#four-active-windows-and-idle-cpu) found more blinking text fields after faster sequential startup. Two fresh Chrome desktops used 0.08257 → 0.08330 s. Only three VMs saw this increase, and the p95 rose from 0.09159 to 0.13481 s. Idle CPU p95 rose in six conditions. Short Chrome observations were noisy.
- **Longer idle checks.** After simultaneous input on four desktops, [two-minute CPU totals](experiments.md#two-minutes-after-the-same-input) fell on four of four further VMs, with medians of 0.177 → 0.098 s for GTK and 3.148 → 2.809 s for Chrome. Chrome's second minute alone rose to 1.785 s from 1.668 s, with increases on three of four VMs.
- **Startup tails.** First-result p50 and p95 fell in every condition, as did warm p50 and p95. On three of ten VMs a single fresh Chrome desktop had a higher median first-result time, and the CLI-only case did so on one. The first use of Chrome on each VM ranged from 3,341 to 11,962 ms. A separate MCP discovery step took up to 4.7 ms longer at p50 in two cases. Handoff startup on a fresh desktop was effectively unchanged, with five VMs favoring each release.
- **Components.** The fresh idle front grew from 40.74 to 40.82 MiB. Its median rose on every VM. The four returning Chrome process trees alone used 829.4 → 837.0 MiB, while the full pool fell to 1,666.4 MiB. The [component table](measurements.md#largest-contributors-on-a-fresh-desktop) shows how shared memory contributions changed. The [driver trials](experiments.md#driver-memory-and-cpu) found a small possible CPU cost on 120 extra form fills. Lossless PNG encoding produced larger attachments in the native probe, 30,774 → 44,613 bytes.
- **Peaks and storage.** For four fresh browsers, median user-slice peak growth was 1,744.0 → 1,601.6 MiB. No service hit `memory.high` or reported an OOM kill. Host swap growth was zero. At least 12,923 MiB of host RAM was available at each settled reading. The data cannot predict behavior under heavy memory pressure. On four returning Chrome profiles the median increase in allocated disk after stop was 0.391 → 0.432 MiB. [Three further restarts](experiments.md#disk-use-after-restarting-chrome) showed variation in Chrome files and stable non-Chrome data.

A separate calculation from the ten archived runs agreed with all 1,182 CSV rows, including counts, p50, p95, sample SD and per-VM direction. The [replay](evidence/challenge.py) accepted a clean copy and rejected 15 invalid comparisons. They covered a timeout, lost and reordered observations, a wrong release, a short trace, unavailable peak measurement, a missing desktop, a short idle window, missing browser children, a missing front, inconsistent PSS, changed CPU affinity, a reduced quota, an OOM kill and a duplicate run.

## Correctness on the installed release

On `50d9aa8` there were **zero observed cross-thread deliveries, lost saved sessions or active evictions** in the checks below. Each ran on a fresh GitHub-hosted Ubuntu 24.04 VM, image `20261129.29.1`, with a disposable `odverify` login. Checks requiring the desktop ran against installed systemd units with the normal limits and real TigerVNC, XFCE, D-Bus, AT-SPI and Google Chrome. The scope and blind spots of each check are in the [test map](verification.md#promise-evidence-and-boundary).

| Layer | Evidence |
|---|---|
| [PR checks](https://github.com/imraghavojha/owndesk/actions/runs/48971090819) | ShellCheck, `tests/run.sh`, Xvfb protocol and GTK tests, grader controls, offline budget checks and deliberately broken allocators. |
| [Separate installed run](https://github.com/imraghavojha/owndesk/actions/runs/48971311357) | `tests/e2e.sh` completed 2 end-to-end and 15 live checks, including the noVNC viewer. No skipped checks. |
| [Extended](https://github.com/imraghavojha/owndesk/actions/runs/48971309132) | 100,000 simulated sequences of 40 events. A subset of 200 ran against the actual shell allocator with a simulated manager. Five planted faults failed as expected. Separate real runs included all 17 installed checks, seven fault scenarios, isolation, soak, tasks and sign-in. |
| [Isolation on two cores](https://github.com/imraghavojha/owndesk/actions/runs/48971599572) | One, two, four and eight concurrent desktops. All 15 native entries and 30 same-origin browser identity checks matched. The third caller at capacity two became ready 740 ms after freeing a slot. |
| [Soak on two cores](https://github.com/imraghavojha/owndesk/actions/runs/48971601648) | 24 lifetimes reusing two IDs, 3,224 keys, 152 full frames, and 12 additional fresh browser starts with an editable competitor. No descriptor growth across the frame sequences. Largest post-warmup increases of 69 KiB in the front and 17 KiB in the worker. |
| [Profile upgrade and recovery](https://github.com/imraghavojha/owndesk/actions/runs/48971309132/job/150622549978) | The original signed in to the local fixture and set a custom XFCE preference. On the candidate, 14 server-side observations matched the browser pages, including after a split into independent accounts, stops, cache pruning and a Chrome crash. |

[Original first](https://github.com/imraghavojha/owndesk/actions/runs/48971729782) and [candidate first](https://github.com/imraghavojha/owndesk/actions/runs/48971733073) used the same six assignments on four variants per release (seeds 211, 212, 301, 302). **Both passed 24/24**, with 2,816 GUI actions and 272 MCP calls each on two cores. The candidate also passed 24/24 on four different variants in the extended job, with 2,816 actions and 273 calls. With a [stricter PDF grader](experiments.md#check-the-graders-treatment-of-empty-cells) on `8c7387d`, [original first](https://github.com/imraghavojha/owndesk/actions/runs/48980946761) and [candidate first](https://github.com/imraghavojha/owndesk/actions/runs/48980949034) again yielded 24/24 on each release with the same four seeds. The [task records](evidence/tasks.csv) include per-task counts and elapsed time. Observers checked actual submissions, calculator output, Unicode files, transferred receipts, a document recovered after a worker kill, ODS formulas and rendered PDF content. Negative controls had to reject plausible wrong results.

Earlier failures remain in the [experiment log](experiments.md) and [fault records](evidence/faults.csv). For example, the old front could leave a terminated worker unreaped until another request arrived. An early task run recorded four failures waiting for that cleanup. Separate tests now check idle reaping and recovery of the saved file. Both releases recovered the documents. Removing Chrome's remaining input grace also failed under contention and was reverted.

All task results here come from deterministic scripts on synthetic inputs. The shared Unix account does not isolate malicious code. A focus change and X11 input cannot be made atomic by the helper. The bounded soak cannot exclude slow leaks. There was no approved budget for real model calls. The [optional paid provider](verification.md#optional-paid-provider) remains unverified. Historical model scores do not enter these results.

## Alternating runs

Original first, A/B/A/B — [48971099251](https://github.com/imraghavojha/owndesk/actions/runs/48971099251), [48972314471](https://github.com/imraghavojha/owndesk/actions/runs/48972314471), [48974923704](https://github.com/imraghavojha/owndesk/actions/runs/48974923704), [48976165638](https://github.com/imraghavojha/owndesk/actions/runs/48976165638), [48978771118](https://github.com/imraghavojha/owndesk/actions/runs/48978771118).

Candidate first, B/A/B/A — [48971101335](https://github.com/imraghavojha/owndesk/actions/runs/48971101335), [48972316739](https://github.com/imraghavojha/owndesk/actions/runs/48972316739), [48974926252](https://github.com/imraghavojha/owndesk/actions/runs/48974926252), [48976167925](https://github.com/imraghavojha/owndesk/actions/runs/48976167925), [48978773495](https://github.com/imraghavojha/owndesk/actions/runs/48978773495).

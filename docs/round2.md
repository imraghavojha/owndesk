# OwnDesk 0.1.0-rc.2 archive

**Historical candidate.** A real browser trace failed and a separate lock test reproduced a related refusal on all four builds. Keep this version for replay. For the build intended for review, use the [latest branch record](https://github.com/imraghavojha/owndesk/blob/cloud/owndesk-release-candidate/docs/round2.md).

**Frozen source** [`b1ab44bf2ba7a0723cea3ba22642bb6720d38d54`](https://github.com/imraghavojha/owndesk/tree/b1ab44bf2ba7a0723cea3ba22642bb6720d38d54) · [XPS guide](xps.md) · [Maintainability](maintainability.md) · [Measurements](release-measurements.md) · [Failure inventory](evidence/round2/attempts.csv) · [History of both rounds](evidence/history/README.md)

**Historical measurements after the maintainability pass.** In the five completed base comparisons with the prior release, one fresh MCP supervisor used 40.83 → 0.95 MiB of PSS and whole attached idle went from 152.0 to 97.6 MiB. Medians after six text calls and the first screenshot were 157.6 → 105.8 MiB. The integrated desktop still has a Python worker per connected client. Browser memory did not meet the 40% stretch target.

[Desktop data](#desktop-results) · [Browser and pressure](#browser-and-pressure-results) · [Installed checks](#installed-checks-on-the-frozen-revision) · [Earlier Luna tasks](#earlier-live-luna-evaluation) · [Bundle reproduction](#installation-material)

Of 83 workflows, 64 passed and 19 failed. The 11 standalone correctness workflows passed. Of 72 measurement workflows, one failed on the candidate and 18 involved control failures. Incomplete trials never supply performance estimates.

### Why this candidate is superseded

The [four-desktop browser trace](evidence/round2/failures/49063518767-web.txt) on the returning profiles of rc.2 recorded 12 of 16 order timings and a tool error 299.6 seconds into the candidate arm. No viewer or competing client was part of that workload. The diagnostic matched the word `takeover`. It cannot distinguish an unavailable batch lock, a unit query failure or a handoff refusal. It did not record the owner. The absence of four timings does not tell us how many concurrent orders reached the server. The run stopped without replaying any action.

The timer checks idle desktops every five minutes. The reaper acquires the same exclusive lock as a new Python call **before** checking lease age. In a separate Xvfb reproduction I kept a live MCP client and its Python worker, used fresh leases and a disposable user-manager fixture, and paused the real reaper in the unit query. Each of `7235f46`, `3850c0f`, `e99abd9` and `b1ab44b` rejected five of five arriving increments with the busy message. The worker counter was still zero after each probe. That reproduces a real failure with the same diagnostic on every version. Timing makes it a plausible explanation for this CI failure. The CI evidence cannot prove its cause. This is a reason to make a narrow correction before handoff. Keep these results separate from the next freeze.

### Maintainability decision

My [review](maintainability.md) applies Theo’s public note and T3 Code’s testing guide, and Tan’s talk via the full caption mirror. The AI Engineer transcript URL returned 403. These are my judgments. I did not contact either person.

* **Theo would likely challenge the extra toolchain and duplicate ownership.** Most of the memory win came from removing the SDK. An [earlier direct comparison](evidence/history/README.md#lightweight-supervisor-comparison) gave 8.10 → 0.86 MiB for lightweight Python versus Rust and 104.35 → 96.96 MiB for the attached desktop. Both needed fixes for blocked writes. Keep one Rust supervisor. It saves roughly 7 MiB more per client and has the integrated lifecycle and failure tests. The build and protocol still need maintenance. The Python tool and persistent worker stay. I made the worker own its writer and held-input state and removed duplicate lease and slot checks.
* **Tan would likely challenge recurring errors left to convention and checks that can pass without observing an outcome.** Closing PyAutoGUI’s private display broke the next window read on rc.1. The [same Xvfb test](verification.md#reproduce-the-x-connection-failure) passes with the worker’s separate connection. This costs a socket. The deferred import remains to save memory for text reads and preserve display binding. I retired completed trial loops, consolidated installed runners, replaced source edits with behavioral faults and required visible confirmation for viewer input. PRs and main pushes now select both fast and installed checks. I exercised the jobs on this branch. I did not create a PR or push to main.

## What changed

* **Desktop startup.** The service initializes accessibility on its private bus, preselects GTK visuals in a short-lived process, and keeps XFCE, its panel, settings, window manager and desktop. Thunar uses D-Bus activation. An existing systemd socket helper becomes the Python application launcher on first use. No additional resident service is required. Launch timing includes the verified result on the first real app.
* **MCP.** The registered Python entry point validates thread identity and replaces itself with one Rust stdio supervisor. The public tool is still `python`. A persistent Python worker retains variables, display binding, PyAutoGUI, accessibility reads, screenshot support and Playwright. The supervisor handles discovery, cancellation, timeouts, client state and reply framing. This removes the resident Python SDK front and its runtime dependencies at the cost of a Rust build and a small protocol implementation to maintain. The test client still exercises the MCP interface independently.
* **Applications.** Chrome starts alongside Playwright. The worker checks the browser owner, profile, endpoint, selected tab and renderer before returning the Page. Chrome launch flags, display size and visual quality are preserved. The desktop keeps its own Google Chrome process tree, profile and Node driver. No shared login process, extra mode or alternative web engine was introduced. Direct AT-SPI reads avoid priming the entire object tree. Calc and clipped text received explicit regression cases.
* **Recovery.** Locks on existing lease ranges track held gestures across clients. Cleanup respects human input and abandoned gestures are cleared on return to agent control. The worker verifies the original input target and waits for the paste before restoring previous clipboard formats. A missing matching acknowledgment can now take four seconds. Stop cleanup checks the actual X server and leaves ambiguous endpoints alone. Profile seeding refuses aliases and live owners. The local fixture checks independent sign-ins after restart, then checks one pre-upgrade login again after rollback and after uninstall and reinstall.

Read the [first decisions](experiments.md), [second decisions](round2-experiments.md) and [verification map](verification.md#promise-evidence-and-boundary) for sources, rejected alternatives and boundary cases.

## Desktop results

Eleven of twelve base comparisons completed. The [prior release left X11 files](evidence/round2/failures/49062575387-compare.txt) after the first CLI-only desktop on one VM. The candidate never started there. The remaining VMs gave 1,056 pool samples, 2,464 cold starts and stops, 11,088 warm responses, 88 queue admissions and 88 handoffs. There were six complete VMs against main and five against the prior release, three of the latter starting with the candidate. Each VM contributed two pool observations per arm per condition.

Against both controls all 24 conditions had lower median whole-pool memory, lower median lifetime CPU and lower median cold time. In the 18 connected conditions, warm median, warm p95 and median trace CPU were all lower. All 44 samples of a single text-only idle desktop, counting fresh and returning, were below 100 MiB (96.48–98.18). After the first image all 44 exceeded it (104.61–106.30).

Each arrow reads **control → candidate**. Memory columns are whole-pool medians. Single-desktop times are p50/p95 in milliseconds. The final column gives median one-desktop trace CPU seconds. Bare is CLI-only, idle has an attached agent, native uses a GTK editor and Chrome has a simple input page. The [full measurements](release-measurements.md) give each sample size, component and standard deviation.

| Control | Workload | 1 desktop MiB | 2 desktops MiB | 4 desktops MiB | Cold ms | Warm ms | Trace CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Main | Bare fresh | 150.9 → 84.9 | 230.9 → 138.0 | 388.3 → 241.4 | 3,284/7,591 → 784/4,341 | — | — |
| Main | Idle fresh | 211.4 → 97.6 | 346.1 → 162.2 | 610.5 → 288.5 | 3,594/4,027 → 723/872 | 30/39 → 15/19 | 0.250 → 0.144 |
| Main | Native fresh | 232.4 → 130.1 | 384.9 → 220.3 | 684.2 → 396.6 | 4,235/4,705 → 1,244/1,472 | 135/143 → 117/121 | 0.419 → 0.228 |
| Main | Chrome fresh | 752.9 → 637.3 | 1,152.1 → 973.4 | 1,932.4 → 1,608.8 | 5,840/14,435 → 1,908/8,443 | 135/143 → 117/121 | 0.528 → 0.307 |
| Main | Chrome returning | 718.1 → 605.5 | 1,097.5 → 913.0 | 1,835.9 → 1,514.6 | 5,248/5,905 → 1,707/2,022 | 136/143 → 117/122 | 0.525 → 0.316 |
| Prior | Bare fresh | 91.1 → 85.0 | 150.1 → 138.1 | 265.2 → 241.6 | 796/1,751 → 780/3,874 | — | — |
| Prior | Idle fresh | 152.0 → 97.6 | 265.3 → 162.1 | 487.6 → 288.5 | 1,137/1,264 → 773/787 | 20/27 → 15/17 | 0.171 → 0.142 |
| Prior | Native fresh | 169.0 → 129.9 | 297.2 → 220.2 | 547.8 → 396.6 | 1,755/1,938 → 1,253/1,410 | 122/124 → 117/119 | 0.303 → 0.231 |
| Prior | Chrome fresh | 677.5 → 636.0 | 1,037.7 → 975.5 | 1,747.0 → 1,608.5 | 2,994/3,478 → 1,922/7,401 | 122/124 → 117/118 | 0.389 → 0.320 |
| Prior | Chrome returning | 646.3 → 605.8 | 992.1 → 914.1 | 1,670.2 → 1,513.0 | 2,920/3,105 → 1,744/1,873 | 122/124 → 117/118 | 0.389 → 0.321 |

### What improved and what got worse

* **Resident memory.** On a fresh desktop against the prior release, the supervisor used 0.95 MiB while the worker used 11.6 MiB, down from 20.1. All direct OwnDesk processes went from 69.7 to 15.4 MiB. The 100 MiB target held only with no apps, before the first image. A CLI-only desktop with no agent still used 85.0 MiB. The original 90% reduction target would require about 21 MiB.
* **First image.** All six text-only conditions were slower on all five VMs compared to the prior release. A fresh desktop went from 47.5 to 53.8 ms at the median. With native and Chrome work already under way it was 46.3 → 40.4 and 48.8 → 43.0 ms. On a separate returning-worker test after native and browser use, five high-detail frames per connection left the supervisor 8.14 → 0.13 and 8.13 → 0.13 MiB larger at the median on the two prior-release VMs. Median image time fell from 200 to 163 ms on one and rose from 264 to 272 ms on the other. All decoded bytes were checked.
* **Tails.** Against the prior release, cold medians fell in 24/24 conditions. P95 rose in two. One fresh CLI desktop measured 1,751 → 3,874 ms at p95 and first Chrome measured 3,478 → 7,401 ms. Each is the maximum of 10. The latter [candidate-first VM](release-measurements.md#first-chrome-use-on-each-comparison-vm-1) recorded 4,385 ms of I/O pressure. On the same VM later fresh profiles took 2,970 → 1,898 ms median. That does not justify deleting the first observation.
* **Concurrency and takeover.** Compared to the prior release, median admission at two busy desktops was 998 → 916 ms. Human takeover at one desktop took 316 → 313 ms with p95 349 → 426 ms. Release through the next verified response was 76 → 72 ms. Six of 24 explicit stop medians increased, by up to 1.24 ms. The worst p95 increase was for one returning Chrome desktop, 306 → 409 ms. Stopping is separate from the faster client disconnect.
* **Idle CPU.** Eight of 24 idle CPU medians rose against the prior release. The largest increase in eight seconds was about 0.002 CPU seconds. Four Chrome desktops after synchronized input used more CPU over two minutes on both VMs against main, 1.776 → 3.835 and 2.099 → 4.997 seconds. Against the prior release, CPU rose from 1.426 to 2.641 seconds on the prior-first VM and fell from 4.731 to 3.878 seconds in reverse order. Chrome was the largest measured contributor in minute two. The candidate’s direct OwnDesk CPU during that minute was zero at the measured precision. Earlier [editor trials](round2-experiments.md#repeated-rich-copies-first-actions-and-client-overlap) also gave no reliable idle CPU win.
* **Components.** Against the prior release, the one-page workload on four fresh desktops used more Chrome memory, 914.0 → 931.9 MiB, and a similar amount in Playwright, 288.8 → 287.8 MiB. The median total process count rose from 143 to 144. Trace CPU fell from 1.597 to 1.316 seconds, including 1.119 → 0.830 seconds in direct OwnDesk processes. Slice peak growth fell from 1,599.2 to 1,459.4 MiB.

## Browser and pressure results

The three-tab workload uses the real Python Playwright API on installed Google Chrome. Each desktop searches 480 rows, changes an iframe selection, downloads and verifies a CSV, submits orders through a dialog, saves the resulting receipts in another tab and returns to a rendered chart. The server checks the orders. The test checks the chart on screen and the saved draft after reload and on the returning profile. All tabs and the Python Page objects stay live for the trace.

Eleven of twelve comparison VMs completed. That gives 2,464 orders in complete pairs. There were ten pool samples per arm in each condition against main and twelve against the prior release. The excluded VM is the failed four-desktop trace described above. The table gives median whole-workload memory after the trace and after a further 30 seconds with all tabs, workers and driver objects still live. Readiness and per-order times are p50/p95.

Across six conditions active PSS fell by 13.9–15.2% against main, and 5.6–8.1% against the prior release. On four fresh desktops versus prior, direct OwnDesk PSS fell from 347.2 to 173.2 MiB, Chrome from 1,352.8 to 1,349.5 and Playwright from 289.4 to 288.8. Both had a median of 154 processes including 72 in Chrome. With returning profiles the combined Chrome and driver memory rose from 1,573.6 to 1,598.5 MiB. See the [component tables](release-measurements.md#three-tab-chrome-with-playwright-1).

For a single desktop with a fresh profile, p95 readiness was 14,607 → 15,290 ms against the prior release. Trace CPU rose from 1.77 to 1.79 seconds with one returning profile. Order p95 rose from 1,078 to 1,083 ms with four fresh desktops. Against main p95 for an order rose with one fresh and two returning desktops.

| Control | Desktops | Active MiB | Retained MiB | Ready ms | Order ms | Trace CPU s |
|---|---:|---:|---:|---:|---:|---:|
| Main | 1 fresh | 897.5 → 770.2 | 838.0 → 709.8 | 6,139/13,710 → 2,319/13,229 | 344/464 → 329/474 | 1.67 → 1.56 |
| Main | 1 returning | 869.6 → 746.2 | 814.7 → 692.1 | 5,572/6,296 → 1,997/2,514 | 352/461 → 328/408 | 1.73 → 1.56 |
| Main | 2 fresh | 1,413.9 → 1,198.6 | 1,301.9 → 1,097.6 | 6,028/6,756 → 2,327/3,124 | 465/626 → 449/550 | 3.49 → 3.30 |
| Main | 2 returning | 1,372.6 → 1,164.1 | 1,252.4 → 1,059.2 | 5,602/6,461 → 2,101/2,545 | 466/561 → 457/570 | 3.55 → 3.37 |
| Main | 4 fresh | 2,408.3 → 2,056.2 | 2,245.8 → 1,865.4 | 5,998/6,735 → 2,583/3,193 | 832/1,033 → 791/1,019 | 7.60 → 7.03 |
| Main | 4 returning | 2,336.6 → 2,011.8 | 2,154.1 → 1,791.5 | 5,717/6,318 → 2,114/2,561 | 821/1,028 → 780/960 | 7.44 → 6.88 |
| Prior | 1 fresh | 816.1 → 770.2 | 756.1 → 710.5 | 3,624/14,607 → 2,531/15,290 | 367/547 → 366/483 | 1.80 → 1.79 |
| Prior | 1 returning | 788.7 → 743.7 | 735.2 → 689.1 | 3,413/3,706 → 2,254/2,570 | 371/475 → 365/452 | 1.77 → 1.79 |
| Prior | 2 fresh | 1,290.6 → 1,199.6 | 1,189.8 → 1,096.7 | 3,577/4,458 → 2,620/3,162 | 506/609 → 488/605 | 3.79 → 3.63 |
| Prior | 2 returning | 1,258.5 → 1,163.1 | 1,149.0 → 1,058.9 | 3,454/3,632 → 2,287/2,561 | 492/591 → 492/589 | 3.64 → 3.64 |
| Prior | 4 fresh | 2,233.2 → 2,051.4 | 2,046.9 → 1,863.6 | 3,586/5,498 → 2,829/3,286 | 878/1,078 → 872/1,083 | 7.80 → 7.66 |
| Prior | 4 returning | 2,163.5 → 2,008.4 | 1,972.7 → 1,789.1 | 3,440/3,644 → 2,270/2,678 | 871/1,085 → 851/1,029 | 7.67 → 7.59 |

### Reclaim, swap and prolonged sessions

All cases use two desktops with three tabs each and real GUI input. The pressure plans apply a temporary memory threshold to the desktop slice after launch. It can be exceeded. Resident PSS and PSS plus proportional swap are separate measures across the whole workload. Each VM scheduled four runs of 32 orders for the pressure tests or two runs of 194 orders for endurance. The table gives medians, order p50/p95 in ms and whole lifecycle CPU seconds for each complete comparison. Missing pairs are shown explicitly.

| Control | Case | VM pairs | Active MiB | Active + swap MiB | Order ms | Lifetime CPU s |
|---|---:|---:|---:|---:|---:|---:|
| Main | pressure | 3/4 | 982.9 → 817.4 | 1,433.9 → 1,138.4 | 410/628 → 383/659 | 23.60 → 20.58 |
| Main | budget | 0/4 | — | — | — | — |
| Main | reclaim | 0/4 | — | — | — | — |
| Main | endurance | 2/2 | 1,368.6 → 1,177.5 | 1,368.6 → 1,177.5 | 408/453 → 398/442 | 85.88 → 81.71 |
| Prior | pressure | 2/4 | 865.8 → 838.9 | 1,205.6 → 1,180.8 | 399/608 → 384/640 | 22.09 → 20.62 |
| Prior | budget | 4/4 | 1,080.4 → 1,070.0 | 1,080.4 → 1,070.0 | 1,993/6,612 → 481/3,874 | 67.58 → 32.68 |
| Prior | reclaim | 4/4 | 1,103.7 → 1,008.4 | 1,103.7 → 1,008.4 | 1,863/5,937 → 1,618/6,032 | 62.89 → 56.52 |
| Prior | endurance | 2/2 | 1,247.8 → 1,172.9 | 1,247.8 → 1,172.9 | 444/518 → 437/512 | 92.94 → 91.63 |

* **840 MiB with swap.** Against main, three complete VMs recorded 982.9 → 817.4 MiB resident and 1,433.9 → 1,138.4 MiB including proportional swap. Sampled peak swap fell from 457.6 to 350.8 MiB. There was still a latency cost at the tail. Order p95 went from 628 to 659 ms. In the [other trial](evidence/round2/failures/49063585991-pressure.txt), main left an X lock and socket after all 32 orders. The candidate completed that run and all six matched traces. The prior release left X11 files after two of six runs. All five recorded candidate traces there completed. The two complete pairs disagreed on the memory direction. Pooled active PSS was 865.8 → 838.9 MiB. Peak sampled swap rose from 347.8 to 361.7 MiB. Prior-release order p95 was 608 → 640 ms and cold p95 was 11,854 → 14,105 ms. The median trace used 10.83 → 10.08 CPU seconds.
* **1,000 MiB without swap, supervisors included.** Each of the four main traces recorded a timeout before the first timed order, after 127.0–137.2 seconds. Both candidate-first traces completed. There was no complete main pair. All four prior-release comparisons completed, eight traces per arm. The median resident gap narrowed to 10.4 MiB while time with a task stalled on memory pressure fell from 18.63 to 4.63 seconds. Median trace CPU fell from 48.12 to 21.40 seconds, but cold start p95 was 13,121 → 13,654 ms.
* **920 MiB without swap, supervisors outside the constrained slice.** None of the four main comparisons completed. Two initial main traces timed out before their first order. Two more had 32 order timings but failed the required desktop process check on the [last measurement](evidence/round2/failures/49064498986-reclaim.txt) or [after 30 quiet seconds](evidence/round2/failures/49064502979-reclaim.txt). Which role was absent or at zero PSS is unknown. One earlier main run in the interrupted series and all three recorded candidate runs finished. All eight traces per arm finished against the prior release. Active PSS went from 1,103.7 to 1,008.4 MiB and median trace CPU from 44.76 to 39.81 seconds. But order p95 went from 5,937 to 6,032 ms. Treat seconds-long stalls as a practical limit.
* **Prolonged sessions.** Each of the eight installed traces ran 194 orders on two desktops over at least 32 minutes. Across the pair, supervisor, worker and Node file descriptors stayed at 18/34/44 on each control and 18/38/44 on the candidate. The earlier rc.1 worker total was 36. The extra X socket per worker costs a descriptor. No growth was seen in these samples. On two VMs against the prior release the candidate used 1,172.9 MiB vs 1,247.8 after the trace. P95 order time was slightly lower, but startup p95 was higher, 4,485 → 9,310 ms with only four starts per arm.
* **Diagnostics.** All four instrumented VM pairs completed the native, Chrome, screenshot, configuration, graphics and disk checks. The reaper fired during the second Chrome minute on all four candidate arms, both prior arms and neither main arm. The timers stayed enabled. Disk after one fresh start and three restarts of each of four Chrome profiles was 28.46–29.28 MiB on the candidate. A four-start fixture cannot establish a long-term growth rate.

### Concurrent first input

All 896 recorded actions without added pressure succeeded. Under pressure, main succeeded on 115/125 with 99 planned rows missing. The prior release succeeded on 219/220 with four missing. The candidate had 448/448. All 11 control misses had recorded a trusted paste but the field was empty. One also registered an input event. The test never replayed a failed action. Three workflows were interrupted by X11 cleanup on the controls. Three completed their sequences and failed on missed inputs. Full sequences contribute their correct interactions to timings and their misses to failure counts.

There were slower cases. For one fresh desktop without added pressure, p95 against the prior release rose from 12,895 to 16,345 ms, with eight observations per arm. With pressure and four fresh desktops without a competing editor, median time went from 6,595 to 6,643 ms with series CPU rising from 12.05 to 12.64 seconds.

The [failed workflow table](release-measurements.md#failed-and-incomplete-workflows) links to sanitized failures. The [inventory](evidence/round2/attempts.csv) counts each attempt by release, including partial work. An incomplete comparison can establish that a failure occurred. It cannot establish the relative speed of the two builds.

### Why the browser target remains out of reach here

The [browser trials](round2-experiments.md#browser-compatibility-and-process-costs) tested changing renderer grouping, shrinking Node heaps, disabling JIT, collecting V8 sooner and reducing loaded Chrome functionality. The alternatives lost compatibility, used more CPU, retained more memory after work, or moved cost to a later operation. For example, disabling forced accessibility saved about 15 MiB and lost page controls in four of four checks. Removing bundled Google integrations saved around 31 MiB. Both were rejected.

An [earlier disconnect experiment](round2-experiments.md#input-fidelity-disconnect-cost-and-the-browser-floor) kept three tabs, an unsaved edit and the whole private desktop alive while removing every agent process, including Node. At one desktop that still used 529.36 MiB against a 479.78 MiB target. At four it used 1,329.49 MiB against 1,280.65 MiB. Trying to force the target with no-swap reclaim also produced timeouts. These are measured limits on these fixtures. They do not prove a theoretical minimum. The release keeps live Python variables and Page objects, the real Chrome sandbox, independent browser trees and unchanged graphics.

## Installed checks on the frozen revision

| Layer | Outcome | What was checked |
|---|---|---|
| [Fast checks](https://github.com/imraghavojha/owndesk/actions/runs/49062505824) | Pass | ShellCheck, `tests/run.sh`, MCP protocol, scheduling, Xvfb workflows, negative controls and grading checks. Xvfb is separate from the installed desktop runs. |
| [Standalone installed](https://github.com/imraghavojha/owndesk/actions/runs/49062514001) | 2 + 15 checks passed, zero skips | `tests/e2e.sh` against the selected installation. Real user manager, unit and binary checks, TigerVNC, XFCE, private D-Bus, Chrome, human takeover through noVNC, disconnect, reattachment and release. |
| [Extended](https://github.com/imraghavojha/owndesk/actions/runs/49062515938) | Pass | 100,000 simulated sequences. 200 CLI differential sequences with a stub manager. All five deliberate faults rejected. Separate installed e2e, isolation, soak, profile upgrade and 24 graded GUI sessions, 2,816 actions. |
| [Faults](evidence/checks/49062515938-faults.txt) and [transfers](evidence/checks/49062515938-transfers.txt) | Pass | Focus loss, worker death, overlapping clients, stale displays, clipboard ownership, tab recovery, interrupted recording and viewer input. On four real displays, 1,200/1,200 transfers preserved the expected text. Seven delayed or transformed cases had a single insertion and restored the clipboard. |
| [Isolation](https://github.com/imraghavojha/owndesk/actions/runs/49063067315) and [soak](https://github.com/imraghavojha/owndesk/actions/runs/49063069504) | Pass on two CPUs | 1, 2, 4 and 8 desktops, 60 verified inputs and 30 browser reads, screenshots and clipboard checks, a queued third desktop and explicit release. Twelve two-identity cycles checked 3,224 typed keys, 152 frames, cleanup and locks. All 12 additional first pastes passed. |
| [Upgrade from main](https://github.com/imraghavojha/owndesk/actions/runs/49062526509) and [upgrade from the prior build](https://github.com/imraghavojha/owndesk/actions/runs/49062518153) | Both passed | An existing closed profile, two desktops seeded from a synthetic login, divergence, stop, restart, prune and a forced Chrome crash. Each recovery checked 14 page reads against the loopback server. Separate rollback and reinstall reads verified the original saved login. |
| Matched GUI tasks against main [A first](https://github.com/imraghavojha/owndesk/actions/runs/49062895516) and [B first](https://github.com/imraghavojha/owndesk/actions/runs/49062897486) | 24/24 each | Six tasks, four variants, two VMs. 2,816 graded actions per release. |
| Matched GUI tasks against prior [A first](https://github.com/imraghavojha/owndesk/actions/runs/49062901202) and [B first](https://github.com/imraghavojha/owndesk/actions/runs/49062903293) | 24/24 each | The same seeds, alternation, tools and independent grading. 2,816 actions per release. |

The [120 scripted session grades](evidence/checks/grades.csv) all passed, including 72 on rc.2. That is 8,448 graded actions in 804 Python calls on rc.2 and 2,816 actions in 272 calls on each control. These are workload and correctness counts. The two matched comparisons reuse the four task variants. No model ran in these jobs. A separate observer read server receipts, Galculator's copied result, exact saved Unicode text and a restored draft after worker death. It checked Calc formulas and values, PDF word positions and rasterized ink, then checked saved output again after stopping the desktop. A wrong result with plausible formatting must fail. The [verification guide](verification.md#tasks-and-evidence-handling) documents the restrictions on tool use and their enforcement limits.

## Earlier live Luna evaluation

**25 of 30 live tasks passed.** Fixed-call replays of those tasks on the other release passed 24 of 30. Neither is an evaluation of the frozen release. The [player records](evidence/history/luna.csv) cover five panels, each with six fresh GPT-6 Luna Medium subagents using the same six task types. The controller relayed checked Python GUI actions through a real installed desktop and returned only the synthetic text observations. Players received no grade or answer key. The dispatcher checked requests and sometimes asked for a correction before execution. Each panel ran the six sessions concurrently, with turns synchronized. The other arm replayed the selected calls, with no live decisions.

| Run and seed | Live build | Live | Replay on the other build | Live calls / actions / retries | Tool seconds live / replay | Slowest live session (s) |
|---|---|---:|---:|---:|---:|---:|
| [49014639212](https://github.com/imraghavojha/owndesk/actions/runs/49014639212) · 742936 | `e0a43e7` | 5/6 | 5/6 | 45 / 70 / 1 | 47.0 / 45.3 | 591 |
| [49023792415](https://github.com/imraghavojha/owndesk/actions/runs/49023792415) · 537203 | `f6b8794` | 6/6 | 6/6 | 48 / 60 / 0 | 60.3 / 57.7 | 426 |
| [49025608610](https://github.com/imraghavojha/owndesk/actions/runs/49025608610) · 537203 | `3850c0f` | 4/6 | 3/6 | 71 / 81 / 2 | 58.8 / 58.5 | 651 |
| [49033427266](https://github.com/imraghavojha/owndesk/actions/runs/49033427266) · 879432 | `3850c0f` | 5/6 | 5/6 | 97 / 67 / 1 | 91.6 / 92.3 | 795 |
| [49034283717](https://github.com/imraghavojha/owndesk/actions/runs/49034283717) · 879432 | `a066737` | 5/6 | 5/6 | 81 / 115 / 0 | 57.1 / 60.9 | 647 |

Each pair used the previous optimized release `3850c0f` on one side. The two runs with seed 537203 used `f6b8794` on the other side. It had the same installed code as `7908429`. For seed 879432 the installed code of `a066737` matched `6ee94e8`. Both live panels on that seed missed the spreadsheet. The prior release had two UI timeouts and repeated recovery dialogs. The newer player committed an empty first row by pressing Enter too soon. In an earlier recovery task a clipped accessibility value prompted a duplicate append. The extra replay failure on seed 537203 involved a different randomized receipt ID. Later pairs held the receipt constant. See [failure details](round2-experiments.md#agent-findings-and-application-recovery).

Four of the five live failures were spreadsheets. Recovery accounted for the fifth. The totals were 342 live calls, 393 audited actions, four exact retries, and 314.8 tool seconds. Tool time sums calls on overlapping desktops. Session wall time includes model, relay and peer delays. Pure inference time, token usage and cost were unavailable. No paid API calls were made. The [historical XPS benchmark](benchmark.md) had different tasks and a different machine. No model score is a resource-performance target.

## How to read the evidence

All measured comparisons use two real installations on the same disposable Ubuntu 24.04 VM. A is either [original main](https://github.com/imraghavojha/owndesk/commit/7235f46117b46d11222d0162d95fe602c10c90d2) or the [prior optimized release](https://github.com/imraghavojha/owndesk/commit/3850c0fb7bb1e76729d669172952ab87383b0400). B is always the frozen rc.2 candidate. Earlier measurements live in the [rc.1 archive](https://github.com/imraghavojha/owndesk/blob/a97466f4a64435547cd519615723c492514cc28c/docs/round2.md). The controls ran on separate sets of VMs. Compare within each set. Installation and selection happen before each arm. For base and three-tab workloads the clock starts before a cold CLI start or MCP connection and continues through the first verified screen or text result. The first page, native launch and driver initialization count. Fresh refers to a new desktop profile. It does not imply an empty OS page cache.

The workload user had two logical CPUs on separate cores and a 200% quota in each timed job. Each ordinary sample waited six seconds after the last start, then measured eight seconds at idle. Warm work runs concurrently. The simultaneous first-input stress test starts the tool clients before the timed calls. Its timings include desktop launch and any competing editor, with client negotiation measured separately in the base suite. Native trials include a queued third request at two occupied desktops and handoff and release at one. Cleanup checks follow the final action. The browser-specific job grades three tabs, editing, orders, downloads and persistence. A pressure run must actually encounter reclaim. The CPU figure for the user slice subtracts the controller's own process CPU and includes shared services. Direct OwnDesk CPU attributes the front, worker, launcher, session and clipboard helpers. Whole PSS includes the clients outside the desktop service, browser children, driver and shared services. Swap is reported separately. PSS is a sum of point-in-time process readings. A process that exits between cgroup enumeration and its memory read can be absent. Disappearing processes are counted in `vanished`. An inaccessible PSS reading or failure to account for a required process fails the measurement. Whole CPU comes from the user slice, including work by short-lived children.

The [tables](release-measurements.md) give start order, sample sizes, medians, p95 values, sample standard deviations, absolute MiB, CPU seconds and milliseconds. A p95 from fewer than 20 samples is the maximum. Several measurements come from each VM. The [run ledger](evidence/round2/attempts.csv) counts complete, failed and missing observations. Timings for incomplete VM pairs are excluded. The first-input checks still count recorded failures. [Offline commands](verification.md#release-candidate) check archive integrity and deliberately challenge the graders.

## Limits for installation

* Test accounts were fresh and synthetic. No XPS hardware, suspend/resume, battery use, real accounts, real identity providers, existing daily profiles or remote networks were tested. Normal browser bitmaps, settings and window behavior were checked on the virtual displays. Font, GPU, Chrome and OS package versions on another machine can change behavior.
* A desktop has a private display, bus, clipboard routing and persistent profile. All run under the same UID. This protects cooperative workflows and catches misrouting. Arbitrary code running as that UID can still access the other files and displays. Finish handoff with explicit release. The human viewer checks used automated noVNC input.
* The longer paste wait protects a measured three-second stall. A page that suppresses or transforms a paste may still use the full four-second wait. After a lost acknowledgment inspect the target before trying again. A focus change immediately after a check is still possible. A bounded soak cannot rule out all leaks.
* Unchanged Chrome flags include basic password storage, disabled sync and component updates, and software rendering. Keep the OS and Google Chrome package updated and handle profile backups as secrets. Keep the installed Chrome version stable while testing profile recovery.

## Installation material

The [manual installed job](https://github.com/imraghavojha/owndesk/actions/runs/49062514001) ran the installer from a clone of the same Git bundle it uploaded. The [owndesk-source artifact](https://github.com/imraghavojha/owndesk/actions/runs/49062514001/artifacts/16654925425) is a GitHub Actions ZIP and may require sign-in. Its scheduled expiry is **20 December 2026 at 03:40:58 UTC**. Download before then if you want the artifact itself.

The SHA-256 below is for **the 22,014,035-byte bundle inside the ZIP**. The downloaded bundle matched an independently generated file, passed Git object checks and reproduced after cloning and repacking.

```text
970de0a669b96dd8d8db004ccfdc9e448955d1b36625d0b02067a0532979628f  owndesk-0.1.0-rc.2.bundle
```

To recreate it after expiry, use an empty working directory and a full Git clone. This produces source without installing anything.

```sh
git clone --branch cloud/owndesk-release-candidate https://github.com/imraghavojha/owndesk.git
cd owndesk
tools/source-bundle.sh ../own-src b1ab44bf2ba7a0723cea3ba22642bb6720d38d54
cd ../own-src
echo '970de0a669b96dd8d8db004ccfdc9e448955d1b36625d0b02067a0532979628f  owndesk-0.1.0-rc.2.bundle' | sha256sum -c -
```

Use the [XPS instructions](xps.md) for configuration, backups, installation, smoke checks and rollback. The review branch has additional records above the frozen source. The bundle itself has the earlier rc.1 report, marked as historical, and the updated rc.2 installation guide and maintainability review. Use the branch for the final rc.2 measurements. Its tip and the GitHub source ZIP are unsuitable substitutes for the named bundle. Installation needs network access, Cargo and pip. The checksum covers the source. The platform, compiler, external packages and generated binaries may vary. This review involved no XPS access, personal browser profiles, deployment, main-branch merge or GitHub release.

## Review checklist

- [ ] Verify the bundle checksum and HEAD. Compare the [integrated source](https://github.com/imraghavojha/owndesk/compare/3850c0fb7bb1e76729d669172952ab87383b0400...b1ab44bf2ba7a0723cea3ba22642bb6720d38d54) against the prior release and [original main](https://github.com/imraghavojha/owndesk/compare/7235f46117b46d11222d0162d95fe602c10c90d2...b1ab44bf2ba7a0723cea3ba22642bb6720d38d54). Review the Rust protocol surface, lease ownership and cancellation paths.
- [ ] Run the [offline evidence checks](verification.md#release-candidate). Read the rejected pairs, failed inputs, cold tails, clipboard fallback and no-swap limits before choosing a pool size.
- [ ] On an appropriate test machine, close all active work and back up stopped profiles privately. Follow the [XPS guide](xps.md) for manual installation and rollback. Start with one synthetic desktop. Check first input, saved documents, a second profile and noVNC disconnect and release before entering a real sign-in.
- [ ] Block rollout if a session is overwritten, a command reaches another desktop, active work is evicted or takeover permits agent input. Keep the previous checkout and stopped profiles until recovery has been checked.

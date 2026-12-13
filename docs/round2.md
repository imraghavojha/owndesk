# OwnDesk 0.1.0-rc.1 review

**Frozen source** [`e99abd9f8c0c345c74220965e6445e0fdee9ea88`](https://github.com/imraghavojha/owndesk/tree/e99abd9f8c0c345c74220965e6445e0fdee9ea88) · [XPS guide](xps.md) · [Measurements](release-measurements.md) · [Failure inventory](evidence/round2/attempts.csv) · [History of both rounds](evidence/history/README.md)

**The MCP supervisor and initial text-only idle targets were met.** On six matched two-CPU VMs against the previous optimized release, one supervisor went from 40.81 to 0.96 MiB and the whole attached idle session went from 151.8 to 97.7 MiB. The medians after the first screenshot were 157.4 and 105.8 MiB. The 40% browser memory target was missed. Native and Chrome workflows still use an independent Python worker per connected session.

[Install the exact build](#installation-material) · [Desktop data](#desktop-results) · [Browser and pressure results](#browser-and-pressure-results) · [Installed checks](#installed-checks-on-the-frozen-revision) · [Earlier Luna tasks](#earlier-live-luna-evaluation) · [Checklist](#review-checklist)

This is the **pre-cleanup** candidate and its historical evidence. Of 83 workflow runs, 62 succeeded and 21 failed. All standalone correctness jobs passed. The failed comparisons involved controls, including missing input, X11 files left after shutdown and incomplete work under pressure. There were no failed recorded candidate rows. Several candidate rows were never reached. Review the lost comparisons and slower cases below before drawing conclusions.

## What changed

* **Desktop startup.** The service initializes accessibility on its private bus, preselects GTK visuals in a short-lived process, and keeps XFCE, its panel, settings, window manager and desktop. Thunar uses D-Bus activation. An existing systemd socket helper becomes the Python application launcher on first use. No additional resident service is required. Launch timing includes the verified result on the first real app.
* **MCP.** The registered Python entry point validates thread identity and replaces itself with one Rust stdio supervisor. The public tool is still `python`. A persistent Python worker retains variables, display binding, PyAutoGUI, accessibility reads, screenshot support and Playwright. The supervisor handles discovery, cancellation, timeouts, client state and reply framing. This removes the resident Python SDK front and its runtime dependencies at the cost of a Rust build and a small protocol implementation to maintain. The test client still exercises the MCP interface independently.
* **Applications.** Chrome starts alongside Playwright. The worker checks the browser owner, profile, endpoint, selected tab and renderer before returning the Page. Chrome launch flags, display size and visual quality are preserved. The desktop keeps its own Google Chrome process tree, profile and Node driver. No shared login process, extra mode or alternative web engine was introduced. Direct AT-SPI reads avoid priming the entire object tree. Calc and clipped text received explicit regression cases.
* **Recovery.** Locks on existing lease ranges track held gestures across clients. Cleanup respects human input and abandoned gestures are cleared on return to agent control. The worker verifies the original input target and waits for the paste before restoring previous clipboard formats. A missing matching acknowledgment can now take four seconds. Stop cleanup checks the actual X server and leaves ambiguous endpoints alone. Profile seeding refuses aliases and live owners. The local fixture checks independent sign-ins after restart, then checks one pre-upgrade login again after rollback and after uninstall and reinstall.

Read the [first decisions](experiments.md), [second decisions](round2-experiments.md) and [verification map](verification.md#promise-evidence-and-boundary) for sources, rejected alternatives and boundary cases.

## Desktop results

All 12 base comparisons completed. That is 1,152 measured pool samples, 2,688 cold starts and stops, 12,096 warm responses, 96 queued admissions and 96 handoffs. No failed sample or timeout occurred in this set. Each control had six VMs, three with each start order, and 12 observations per arm in each pool condition. Comparing the candidate to the paired control, whole-pool median PSS and median lifecycle CPU were lower on every VM in all 24 conditions. Pooled p50 and p95 cold times were lower in all 24. The 18 connected conditions also had lower pooled p50 and p95 warm times and lower median trace CPU.

Each arrow gives **control → candidate**. The first three numeric columns give whole-pool median PSS. Times are p50/p95 for a single desktop in milliseconds. The last column is median CPU seconds for the one-desktop trace. Native is a real GTK editor probe. Chrome here has one simple input page. See the [full measurements](release-measurements.md) for all counts, fresh and returning states, SD, components and limits.

| Control | Workload | 1 desktop MiB | 2 desktops MiB | 4 desktops MiB | Cold ms | Warm ms | Trace CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Main | Bare fresh | 151.2 → 84.9 | 231.1 → 138.0 | 388.2 → 241.4 | 3,262/7,174 → 754/3,417 | — | — |
| Main | Idle fresh | 211.5 → 97.8 | 346.4 → 162.5 | 610.5 → 288.8 | 3,559/3,996 → 598/878 | 28/40 → 13/19 | 0.218 → 0.123 |
| Main | Native fresh | 232.5 → 130.1 | 385.1 → 220.5 | 684.5 → 396.5 | 4,204/4,693 → 1,081/1,472 | 133/144 → 116/120 | 0.387 → 0.208 |
| Main | Chrome fresh | 752.0 → 637.0 | 1,151.2 → 974.5 | 1,933.1 → 1,605.6 | 5,752/13,744 → 1,789/7,586 | 133/145 → 116/120 | 0.491 → 0.288 |
| Main | Chrome returning | 720.5 → 606.8 | 1,101.4 → 917.0 | 1,839.5 → 1,519.7 | 5,168/5,985 → 1,483/2,057 | 133/144 → 116/121 | 0.485 → 0.288 |
| Prior | Bare fresh | 91.2 → 85.0 | 150.3 → 137.9 | 265.4 → 241.4 | 827/8,103 → 787/1,491 | — | — |
| Prior | Idle fresh | 151.8 → 97.7 | 265.3 → 162.4 | 487.6 → 288.7 | 1,081/1,325 → 716/855 | 20/24 → 15/18 | 0.161 → 0.141 |
| Prior | Native fresh | 169.1 → 130.1 | 297.3 → 220.2 | 548.1 → 396.5 | 1,718/1,970 → 1,214/1,451 | 122/125 → 117/119 | 0.299 → 0.226 |
| Prior | Chrome fresh | 677.3 → 636.5 | 1,037.7 → 971.9 | 1,743.5 → 1,606.2 | 3,181/12,167 → 2,037/11,625 | 122/126 → 117/120 | 0.387 → 0.311 |
| Prior | Chrome returning | 645.8 → 606.0 | 992.7 → 914.1 | 1,662.2 → 1,515.3 | 2,895/3,213 → 1,667/1,980 | 122/126 → 117/120 | 0.388 → 0.315 |

### What improved and what got worse

* **The MCP target is met for the stdio process.** Against the prior release at fresh idle the front went from 40.81 to 0.96 MiB, the Python worker from 20.1 to 11.6 MiB, and all direct OwnDesk processes from 69.7 to 15.4 MiB. The target should not be applied to the combined worker and supervisor. On four fresh Chrome desktops the aggregate front dropped from 155.32 to 1.82 MiB. Once apps were running the workers were larger in all 12 native and Chrome conditions. Four fresh workers went from 67.81 to 70.09 MiB for native and from 113.55 to 114.91 MiB for Chrome.
* **The desktop target depends on use.** All 48 candidate measurements for one attached desktop without apps were below 100 MiB after settling, including both profile states. They ranged from 96.49 to 98.20 MiB. Immediately after six text calls and one screenshot, all 48 were above 100 MiB. In the prior-release comparison, fresh post-trace medians were 157.4 → 105.8 MiB. The worker loads image and input code on demand. Even a fresh CLI-only session, with no agent attached, used about 85 MiB. The original 90% reduction from main would require about 21 MiB.
* **An idle worker pays for its first image.** Compared with the previous release, the first requested view after text-only work was slower on all six VMs for every idle condition. One fresh desktop went from 47.1 → 57.0 ms median. With image support already used by the first interaction, native and Chrome views went from 47.2 → 41.0 and 49.1 → 42.3 ms respectively. The separate stress probe verified every byte of each complex frame. Median retained front growth on the two prior-control VMs went from 8.12 and 8.13 MiB to 0.12 MiB each.
* **Cold tails matter.** The highest fresh Chrome time in the prior comparison was 12,167 ms for A and 11,625 ms for B. Those observations came from different VMs with the respective arm first. Their user slices recorded 7,164 and 7,998 ms of I/O pressure. Later fresh profiles on the candidate-first VM took 2,693 ms on A at the median and 1,556 ms on B. The [first-use table](release-measurements.md#first-chrome-use-on-each-comparison-vm-1) keeps the outliers. There are only 12 single-desktop samples per arm, so p95 is the maximum. The same caveat applies to one fresh CLI desktop. Its start CPU median fell, while p95 rose from 1.116 to 1.167 CPU seconds.
* **Idle CPU remains mixed.** Over eight seconds, 15 of 24 pooled medians rose against the prior release. The largest increase was about 0.004 CPU seconds. Direct OwnDesk idle medians were zero on both at the recorded precision. Against main, median idle CPU rose with four native desktops in both profile states. The largest p95 increase against main occurred with two returning Chrome desktops, from 0.073 to 0.215 CPU seconds. After synchronized input, two paired VMs with four Chrome desktops spent 2.611 → 2.694 CPU seconds over two minutes. End PSS was 1,674.9 → 1,533.3 MiB. The longer [editor trials](round2-experiments.md#repeated-rich-copies-first-actions-and-client-overlap) also gave no reliable idle CPU win.
* **Shutdown is sensitive to the workload.** Versus the prior release, eight of 24 stop medians rose. The largest increase was 168.6 → 192.0 ms for four returning native desktops. Explicit stop excludes the faster client disconnect. Fresh queued admission at two occupied desktops was 923 → 840 ms against the prior release and 8,221 → 760 ms against main. Fresh native takeover was 335 → 305 ms median against the prior release, with p95 366 → 372 ms. Release and the first verified response took 80 → 75 ms.
* **Savings mostly came from outside Chrome.** Against the prior release, four fresh one-page Chrome process trees grew from 914.1 → 930.3 MiB. Playwright's Node drivers used 288.1 → 287.2 MiB. The total fell from 1,743.5 → 1,606.2 MiB. Four-desktop trace CPU was 1.517 → 1.280 seconds, including 1.072 → 0.804 in direct OwnDesk. Slice peak growth went from 1,598.1 → 1,456.6 MiB. The extra retained disk after stopping four returning Chrome desktops was small, 0.391 → 0.438 MiB against the prior release.

## Browser and pressure results

The three-tab workload uses the real Python Playwright API on installed Google Chrome. Each desktop searches 480 rows, changes an iframe selection, downloads and verifies a CSV, submits orders through a dialog, saves the resulting receipts in another tab and returns to a rendered chart. The server checks the orders. The test checks the chart on screen and the saved draft after reload and on the returning profile. All tabs and the Python Page objects stay live for the trace.

All 12 browser comparison VMs completed 2,688 orders. The table gives active whole-workload PSS after the trace, retained PSS 30 seconds later, time to the first correct result and order latency at p50/p95, and CPU for the trace. Each condition has 12 pool samples per arm. The workload includes the entire browser tree, desktop, worker, supervisor, Playwright and shared user processes.

Against the prior build, active memory fell by 5.5–8.3% across these six conditions, and against main by 14.1–15.4%. Each comparison is direct. On four fresh desktops in the prior comparison, direct OwnDesk processes went from 347.3 to 171.1 MiB, Chrome from 1,355.5 to 1,351.9 MiB and Playwright from 289.1 to 288.7 MiB. There were 154 processes at the median in both builds. Peak and post-stop data are in the [component tables](release-measurements.md#three-tab-chrome-with-playwright-1).

The order latency distribution has a cost. Versus the prior release, p95 rose in the one- and two-desktop conditions. For one fresh desktop median trace CPU also rose 1.63 → 1.64 seconds. For four returning desktops, Chrome PSS rose 1,303.7 → 1,310.2 MiB and quiet CPU over the 30 seconds rose 0.51 → 0.58 seconds. The four-desktop lifetime CPU median there fell 26.87 → 25.10 seconds.

| Control | Desktops | Active MiB | Retained MiB | Ready ms | Order ms | Trace CPU s |
|---|---:|---:|---:|---:|---:|---:|
| Main | 1 fresh | 896.5 → 767.6 | 837.9 → 708.8 | 6,082/14,797 → 2,679/10,340 | 381/539 → 367/491 | 1.77 → 1.66 |
| Main | 1 returning | 867.2 → 744.9 | 812.4 → 690.3 | 5,638/6,556 → 2,167/2,657 | 364/485 → 365/438 | 1.73 → 1.64 |
| Main | 2 fresh | 1,415.0 → 1,196.5 | 1,303.6 → 1,095.8 | 6,096/6,960 → 2,514/3,292 | 505/649 → 486/626 | 3.68 → 3.50 |
| Main | 2 returning | 1,377.5 → 1,166.2 | 1,256.4 → 1,059.5 | 5,663/6,529 → 2,134/2,690 | 500/633 → 476/618 | 3.63 → 3.43 |
| Main | 4 fresh | 2,413.0 → 2,052.8 | 2,246.3 → 1,861.9 | 6,043/6,956 → 2,661/3,348 | 879/1,166 → 847/1,120 | 7.92 → 7.32 |
| Main | 4 returning | 2,350.0 → 2,011.5 | 2,150.3 → 1,790.7 | 5,628/6,496 → 2,182/2,701 | 892/1,147 → 841/1,087 | 8.00 → 7.25 |
| Prior | 1 fresh | 814.6 → 769.5 | 757.5 → 709.6 | 3,820/13,803 → 2,314/10,140 | 376/496 → 353/530 | 1.63 → 1.64 |
| Prior | 1 returning | 792.3 → 745.1 | 736.7 → 691.8 | 3,264/3,842 → 2,134/2,729 | 364/463 → 357/472 | 1.62 → 1.61 |
| Prior | 2 fresh | 1,293.2 → 1,196.1 | 1,191.5 → 1,095.5 | 3,256/4,034 → 2,462/3,368 | 482/622 → 469/624 | 3.35 → 3.34 |
| Prior | 2 returning | 1,257.9 → 1,163.9 | 1,150.5 → 1,057.1 | 3,289/3,795 → 2,134/2,710 | 483/603 → 470/619 | 3.38 → 3.38 |
| Prior | 4 fresh | 2,234.3 → 2,050.0 | 2,048.5 → 1,861.9 | 3,357/3,996 → 2,623/3,346 | 856/1,177 → 842/1,109 | 7.39 → 7.26 |
| Prior | 4 returning | 2,185.8 → 2,008.5 | 1,973.1 → 1,788.6 | 3,268/3,873 → 2,179/2,782 | 842/1,149 → 816/1,148 | 7.22 → 7.18 |

### Reclaim, swap and prolonged sessions

All cases use two desktops with three tabs each and real GUI input. The pressure plans apply a temporary memory threshold to the desktop slice after launch. It can be exceeded. Resident PSS and PSS plus proportional swap are separate measures across the whole workload. Each VM scheduled four runs of 32 orders for the pressure tests or two runs of 194 orders for endurance. The table gives medians, order p50/p95 in ms and whole lifecycle CPU seconds for each complete comparison. Missing pairs are shown explicitly.

| Control | Case | VM pairs | Active MiB | Active + swap MiB | Order ms | Lifetime CPU s |
|---|---:|---:|---:|---:|---:|---:|
| Main | pressure | 0/4 | — | — | — | — |
| Main | budget | 0/4 | — | — | — | — |
| Main | reclaim | 0/4 | — | — | — | — |
| Main | endurance | 2/2 | 1,380.7 → 1,180.5 | 1,380.7 → 1,180.5 | 441/521 → 431/497 | 95.00 → 89.50 |
| Prior | pressure | 2/4 | 933.5 → 797.4 | 1,280.8 → 1,139.9 | 399/632 → 393/697 | 22.35 → 21.34 |
| Prior | budget | 4/4 | 1,080.1 → 1,074.2 | 1,080.1 → 1,074.2 | 2,670/9,504 → 504/4,505 | 64.78 → 31.40 |
| Prior | reclaim | 3/4 | 1,099.2 → 1,015.3 | 1,099.2 → 1,015.3 | 3,218/8,853 → 1,634/5,805 | 70.56 → 54.25 |
| Prior | endurance | 2/2 | 1,262.6 → 1,188.2 | 1,262.6 → 1,188.2 | 519/566 → 507/570 | 112.14 → 109.38 |

* **840 MiB with swap.** All four main workloads and two of six prior-release workloads left an X11 socket and lock after completing their 32 orders. The candidate finished all eight recorded traces including shutdown. Main had no complete pairs. The two complete comparisons with the prior release both ran A first. There the candidate's active PSS was 136.1 MiB lower, sampled peak swap fell from 368.2 to 348.5 MiB, and time with at least one task stalled on memory pressure rose from 0.308 to 0.423 seconds. Trace CPU rose from 10.74 to 10.85 seconds. These are descriptive results from two VMs with an order bias.
* **1,000 MiB without swap, supervisors included.** The main control returned MCP errors in all four workloads. Three ended with zero timed orders after 127.8–139.8 seconds. The fourth logged 18 orders before reporting a timeout at about 235 seconds. A timeout label was recorded only in this last case. Both candidate-first workloads completed 32 orders. No main pair completed. All eight candidate runs paired with the prior release completed. There the active PSS gap narrowed to 5.9 MiB. User-slice memory stall time fell from 18.13 to 3.67 seconds at the median.
* **920 MiB without swap, supervisors measured outside the constrained slice.** Four of five recorded main runs failed during the trace before the first timed order, with MCP errors after 127–133 seconds. No timeout category was detected. Main's one full trace took 328 seconds. The prior build left X11 files after one of its eight runs. All 11 recorded candidate traces completed. Three prior VMs supplied usable comparisons.
* **Prolonged sessions.** All eight traces completed, each with 194 orders across two desktops and at least 32 minutes between the first and last scheduled inputs. The sampled supervisor, worker and Node descriptor totals stayed constant within each trace, at 18/34/44 on both controls and 18/36/44 on the candidate. There was no monotonic descriptor growth. The increase of two worker descriptors is real. The prior-build comparison showed slightly higher order p95 and higher Chrome memory, 787.7 → 794.8 MiB.
* **Instrumented diagnostic.** One of the [four-desktop profiles](evidence/round2/failures/49055669101-profile.txt) stopped while measuring original main. The process inventory detected a workload outside the measured groups. Its identity was not retained. The candidate arm had finished. That VM contributes no comparison. Only one paired main diagnostic and two paired prior diagnostics remain.

### First input under contention

The simultaneous first-action test includes empty desktops and a competing editor. Without added pressure all three builds were correct on all 896 recorded actions, 224 per arm for each control. Under pressure, main had 176/179 correct, with 45 scheduled actions missing. The prior build had 218/224. All 448 candidate actions under pressure succeeded. In each control miss the expected field was empty despite a trusted paste. Four misses had also fired a trusted input event. The test observed the result without replaying the action. Two main workflows were incomplete. Three prior workflows finished their samples and failed on correctness. All five are counted as failures.

Timing uses only correct actions from complete series. The candidate had some worse tails. Fresh single-desktop startup without pressure peaked at 17,833 ms against 12,728 ms on main, with eight observations each. With pressure and four fresh desktops without competing editors the prior-build comparison was 7,389 → 9,290 ms at p95. With competing editors it was 8,388 → 8,885 ms. Three prior misses in that last condition are absent from its latency distribution.

The [failed workflow table](release-measurements.md#failed-and-incomplete-workflows) links to sanitized failures. The [inventory](evidence/round2/attempts.csv) counts each attempt by release, including partial work. An incomplete comparison can establish that a failure occurred. It cannot establish the relative speed of the two builds.

### Why the browser target remains out of reach here

The [browser trials](round2-experiments.md#browser-compatibility-and-process-costs) tested changing renderer grouping, shrinking Node heaps, disabling JIT, collecting V8 sooner and reducing loaded Chrome functionality. The alternatives lost compatibility, used more CPU, retained more memory after work, or moved cost to a later operation. For example, disabling forced accessibility saved about 15 MiB and lost page controls in four of four checks. Removing bundled Google integrations saved around 31 MiB. Both were rejected.

An [earlier disconnect experiment](round2-experiments.md#input-fidelity-disconnect-cost-and-the-browser-floor) kept three tabs, an unsaved edit and the whole private desktop alive while removing every agent process, including Node. At one desktop that still used 529.36 MiB against a 479.78 MiB target. At four it used 1,329.49 MiB against 1,280.65 MiB. Trying to force the target with no-swap reclaim also produced timeouts. These are measured limits on these fixtures. They do not prove a theoretical minimum. The release keeps live Python variables and Page objects, the real Chrome sandbox, independent browser trees and unchanged graphics.

## Installed checks on the frozen revision

| Layer | Outcome | What was checked |
|---|---|---|
| [Fast checks](https://github.com/imraghavojha/owndesk/actions/runs/49055076743) | Pass | ShellCheck, `tests/run.sh`, MCP protocol, scheduling, Xvfb workflows, negative controls and grading checks. Xvfb is separate from the installed desktop runs. |
| [Standalone installed](https://github.com/imraghavojha/owndesk/actions/runs/49055088945) | 2 + 15 checks passed, zero skips | `tests/e2e.sh` against the selected installation. Real user manager, unit and binary checks, TigerVNC, XFCE, private D-Bus, Chrome, human takeover through noVNC, disconnect, reattachment and release. |
| [Extended](https://github.com/imraghavojha/owndesk/actions/runs/49055091298) | Pass | 100,000 simulated sequences. 200 CLI differential sequences with a stub manager. All five deliberate faults rejected. Separate installed e2e, isolation, soak, profile upgrade and 24 graded GUI sessions, 2,816 actions. |
| [Faults](evidence/checks/49055091298-faults.txt) and [transfers](evidence/checks/49055091298-transfers.txt) | Pass | Focus loss, worker death, overlapping clients, stale displays, clipboard ownership, tab recovery, interrupted recording and viewer input. On four real displays, 1,200/1,200 transfers preserved the expected text. Seven delayed or transformed cases had a single insertion and restored the clipboard. |
| [Isolation](https://github.com/imraghavojha/owndesk/actions/runs/49057698535) and [soak](https://github.com/imraghavojha/owndesk/actions/runs/49057700907) | Pass on two CPUs | 1, 2, 4 and 8 desktops, 60 verified inputs and 30 browser reads, screenshots and clipboard checks, a queued third desktop and explicit release. Twelve two-identity cycles checked 3,224 typed keys, 152 frames, cleanup and locks. All 12 additional first pastes passed. |
| [Upgrade from main](https://github.com/imraghavojha/owndesk/actions/runs/49055103424) and [upgrade from the prior build](https://github.com/imraghavojha/owndesk/actions/runs/49055093641) | Both passed | An existing closed profile, two desktops seeded from a synthetic login, divergence, stop, restart, prune and a forced Chrome crash. Each recovery checked 14 page reads against the loopback server. Separate rollback and reinstall reads verified the original saved login. |
| Matched GUI tasks against main [A first](https://github.com/imraghavojha/owndesk/actions/runs/49057095368) and [B first](https://github.com/imraghavojha/owndesk/actions/runs/49057098389) | 24/24 each | Six tasks, four variants, two VMs. 2,816 graded actions per release. |
| Matched GUI tasks against prior [A first](https://github.com/imraghavojha/owndesk/actions/runs/49057599703) and [B first](https://github.com/imraghavojha/owndesk/actions/runs/49057601586) | 24/24 each | The same seeds, alternation, tools and independent grading. 2,816 actions per release. |

The [120 scripted session grades](evidence/checks/grades.csv) include 72 candidate sessions. The two matched comparisons reuse the four task variants. A separate observer read server receipts, Galculator's copied result, exact saved Unicode text and a restored draft after worker death. It checked Calc formulas and values, PDF word positions and rasterized ink, then checked saved output again after stopping the desktop. A wrong result with plausible formatting must fail. The [verification guide](verification.md#tasks-and-evidence-handling) documents the restrictions on tool use and their enforcement limits.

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

Every matched comparison uses two real installations on the same disposable Ubuntu 24.04 VM. A is either [original main](https://github.com/imraghavojha/owndesk/commit/7235f46117b46d11222d0162d95fe602c10c90d2) or the [prior optimized release](https://github.com/imraghavojha/owndesk/commit/3850c0fb7bb1e76729d669172952ab87383b0400). B is always the frozen candidate. The controls ran on separate sets of VMs. Compare within each set. Installation and selection happen before each arm. For base and three-tab workloads the clock starts before a cold CLI start or MCP connection and continues through the first verified screen or text result. The first page, native launch and driver initialization count. Fresh refers to a new desktop profile. It does not imply an empty OS page cache.

The workload user had two logical CPUs on separate cores and a 200% quota in each timed job. Each ordinary sample waited six seconds after the last start, then measured eight seconds at idle. Warm work runs concurrently. The simultaneous first-input stress test starts the tool clients before the timed calls. Its timings include desktop launch and any competing editor, with client negotiation measured separately in the base suite. Native trials include a queued third request at two occupied desktops and handoff and release at one. Cleanup checks follow the final action. The browser-specific job grades three tabs, editing, orders, downloads and persistence. A pressure run must actually encounter reclaim. The CPU figure for the user slice subtracts the controller's own process CPU and includes shared services. Direct OwnDesk CPU attributes the front, worker, launcher, session and clipboard helpers. Whole PSS includes the clients outside the desktop service, browser children, driver and shared services. Swap is reported separately.

The [tables](release-measurements.md) give start order, sample sizes, medians, p95 values, sample standard deviations, absolute MiB, CPU seconds and milliseconds. A p95 from fewer than 20 samples is the maximum. Several measurements come from each VM. The [run ledger](evidence/round2/attempts.csv) counts complete, failed and missing observations. Timings for incomplete VM pairs are excluded. The first-input checks still count recorded failures. [Offline commands](verification.md#release-candidate) check archive integrity and deliberately challenge the graders.

## Limits for installation

* Test accounts were fresh and synthetic. No XPS hardware, suspend/resume, battery use, real accounts, real identity providers, existing daily profiles or remote networks were tested. Normal browser bitmaps, settings and window behavior were checked on the virtual displays. Font, GPU, Chrome and OS package versions on another machine can change behavior.
* A desktop has a private display, bus, clipboard routing and persistent profile. All run under the same UID. This protects cooperative workflows and catches misrouting. Arbitrary code running as that UID can still access the other files and displays. Finish handoff with explicit release. The human viewer checks used automated noVNC input.
* The longer paste wait protects a measured three-second stall. A page that suppresses or transforms a paste may still use the full four-second wait. After a lost acknowledgment inspect the target before trying again. A focus change immediately after a check is still possible. A bounded soak cannot rule out all leaks.
* Unchanged Chrome flags include basic password storage, disabled sync and component updates, and software rendering. Keep the OS and Google Chrome package updated and handle profile backups as secrets. Keep the installed Chrome version stable while testing profile recovery.

## Installation material

The [manual installed job](https://github.com/imraghavojha/owndesk/actions/runs/49055088945) ran the installer from a clone of the same Git bundle it uploaded. The [owndesk-source artifact](https://github.com/imraghavojha/owndesk/actions/runs/49055088945/artifacts/16651113862) is a GitHub Actions ZIP and may require sign-in. Its scheduled expiry is **20 December 2026 at 02:16:27 UTC**. Download before then if you want the artifact itself.

The SHA-256 below is for **the 18,069,157-byte bundle inside the ZIP**. The downloaded bundle matched an independently generated file, passed Git object checks and reproduced after cloning and repacking.

```text
06ce8c64275684311b9081b1ca2922c84815aa6e2f05141b80c0cede617c88b0  owndesk-0.1.0-rc.1.bundle
```

To recreate it after expiry, use an empty working directory and a full Git clone. This produces source without installing anything.

```sh
git clone --branch cloud/owndesk-release-candidate https://github.com/imraghavojha/owndesk.git
cd owndesk
tools/source-bundle.sh ../own-src e99abd9f8c0c345c74220965e6445e0fdee9ea88
cd ../own-src
echo '06ce8c64275684311b9081b1ca2922c84815aa6e2f05141b80c0cede617c88b0  owndesk-0.1.0-rc.1.bundle' | sha256sum -c -
```

Use the [XPS instructions](xps.md) for configuration, backups, installation, smoke checks and rollback. The review branch has additional records above the frozen source. Its tip and the GitHub source ZIP are unsuitable substitutes for the named bundle. Installation needs network access, Cargo and pip. The checksum covers the source. The platform, compiler, external packages and generated binaries may vary. This review involved no XPS access, personal browser profiles, deployment, main-branch merge or GitHub release.

## Review checklist

- [ ] Verify the bundle checksum and HEAD. Compare the [integrated source](https://github.com/imraghavojha/owndesk/compare/3850c0fb7bb1e76729d669172952ab87383b0400...e99abd9f8c0c345c74220965e6445e0fdee9ea88) against the prior release. Review the Rust protocol surface, lease ownership and cancellation paths.
- [ ] Run the [offline evidence checks](verification.md#release-candidate). Read the rejected pairs, failed inputs, cold tails, clipboard fallback and no-swap limits before choosing a pool size.
- [ ] On an appropriate test machine, close all active work and back up stopped profiles privately. Follow the [XPS guide](xps.md) for manual installation and rollback. Start with one synthetic desktop. Check first input, saved documents, a second profile and noVNC disconnect and release before entering a real sign-in.
- [ ] Block rollout if a session is overwritten, a command reaches another desktop, active work is evicted or takeover permits agent input. Keep the previous checkout and stopped profiles until recovery has been checked.

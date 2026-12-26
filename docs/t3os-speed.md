# OwnDesk speed and correctness on the XPS and six paired VMs

**Historical baseline.** See the [manager results and deployment](desktop-manager.md) for the subsequent builds.

26 December 2026 · [Installed runtime 5a5b7d3](https://github.com/imraghavojha/owndesk/commit/5a5b7d313095aecbf2e1a64c02a071d9b39ca382) · [T3OS 0.0.6](https://github.com/pingdotgg/t3os/tree/808d72338a3f6459b57f8f6be5b9ac6f38ce233f) · [Replay method and verification commands](../bench/cloud-paired/README.md)

## Six paired VM results

[Paired run](https://github.com/imraghavojha/owndesk/actions/runs/51917635301) · [Raw inputs to the checker](../bench/cloud-paired/evidence/51917635301) · [Installed suites](https://github.com/imraghavojha/owndesk/actions/runs/51917634375) · [Fast suite](https://github.com/imraghavojha/owndesk/actions/runs/51917635268)

Six disposable Ubuntu 24.04 hosts ran both desktop components under separate accounts. Each side used the same Chrome binary, two CPU cores, 6 GiB RAM and no swap. Each went first on three hosts. The scripts drove real applications through MCP. Each task ran with one, two and four clients per host, yielding 42 submissions per task and stack. The local site checked actual requests. The grader checked the saved files, CSV contents and download counts. The lab flags the entire pair for a failure on either side. All six pairs were red. Five had only T3OS failures and one had failures on both stacks.

Rates scale measured wall time to one hour. They exclude provisioning, deliberate idle, model inference and human intervention. The queue uses three waves of new identities per width with cleanup before reuse. This is a throughput test of fresh desktops. The separate admission check tests whether a third client waits at a cap of two. Hardware-specific XPS policy, external networks, the T3OS USB installer and full production agent workloads are outside this experiment.

**OwnDesk delivered more correct work on the six-task mix. T3OS usually finished a shared success sooner.** T3OS won 142 of 234 paired successes. OwnDesk won 92. The median paired gap was 87 ms in T3OS's favor. On the 92 batches where both stacks passed every task, T3OS completed 5,100 jobs per hour before cleanup versus 5,006 for OwnDesk. The large overall throughput difference depends heavily on errors and timeouts.

| All 252 mixed submissions per stack | OwnDesk | T3OS |
|---|---:|---:|
| Correct | 251 | 235 |
| Correct per hour before cleanup | 4,906 | 2,929 |
| Correct per hour through cleanup | 4,058 | 2,492 |
| Median private screen | 490 ms | 227 ms |
| Median first verified input when reached | 1,369 ms | 1,232 ms |
| Median correct completion within each stack | 1,564 ms | 1,573 ms |
| All-attempt completion p95 | 4,012 ms | Unreached |
| Median batch stop | 276 ms | 152 ms |
| CPU seconds per correct job before cleanup | 1.193 | 1.336 |
| Median proportional memory after four form jobs | 1,160 MiB | 1,364 MiB |

The two separate completion medians describe different sets of successful jobs. Use paired differences to answer which finished sooner. The all-attempt p95 treats missed jobs as unfinished. Both stacks passed all six admission checks. Neither recorded an out-of-memory kill.

**The most repeatable T3OS advantage was starting and retiring desktops.** It reached the private screen sooner in all 42 empty desktop pairs. Across shared mixed successes the average startup penalty for OwnDesk was 34 ms with one client and 415 ms with four. On the separate queue both stacks passed 126/126, and T3OS delivered 15.5% more jobs per hour. On average an OwnDesk job waited 232 ms longer for a worker and spent 270 ms longer reaching the screen. Faster later stages recovered part of that time. T3OS also won 41 of 42 browser-to-editor pairs. The exposed gaps remain in this build.

**Failures.** In the four-client Chrome form on seed 18504, OwnDesk's second client saw the ready page and sent keyboard input. The server never observed the exact first field, and no order was submitted. A [four-client replay on the XPS](../bench/cloud-paired/evidence/xps/parallel-orders.jsonl) produced four correct orders and CSVs. The original miss remains unexplained and counted. T3OS missed four Unicode editor focuses, three form inputs, two downloads, two recovery saves and six return visits, including two failed enrollments. These observations identify the failing checks. They cannot distinguish application, environment and driver causes.

The synthetic return visit allowed re-identification. OwnDesk retained the fixture cookie in 42/42 trials. No T3OS visit reported a retained cookie. Excluding the entire return-visit task still yields 4,061 versus 2,625 correct jobs per hour through cleanup. This test says nothing about real third-party sign-ins.

### By task and concurrency

| Workload | Correct OwnDesk | Correct T3OS | Correct/h OwnDesk | Correct/h T3OS | OwnDesk faster / both passed | Median paired gap, ms |
|---|---:|---:|---:|---:|---:|---:|
| Six tasks | 251/252 | 235/252 | 4,058 | 2,492 | 92/234 | +87 |
| One active | 36/36 | 33/36 | 3,135 | 1,958 | 17/33 | -15 |
| Two active | 72/72 | 68/72 | 4,171 | 2,759 | 32/68 | +14 |
| Four active | 143/144 | 134/144 | 4,320 | 2,538 | 43/133 | +210 |
| Two saves | 42/42 | 42/42 | 7,868 | 9,796 | 19/42 | +14 |
| Chrome order and CSV | 41/42 | 37/42 | 2,847 | 1,354 | 3/36 | +299 |
| Chrome to editor | 42/42 | 42/42 | 2,554 | 3,260 | 1/42 | +567 |
| Unicode with decoy | 42/42 | 38/42 | 5,073 | 1,678 | 38/38 | -1,374 |
| Editor recovery | 42/42 | 40/42 | 5,995 | 4,603 | 13/40 | +91 |
| Synthetic return visit | 42/42 | 36/42 | 4,046 | 1,949 | 18/36 | -21 |
| Queued editor | 126/126 | 126/126 | 8,392 | 9,689 | 45/126 | +189 |
| Private screen only | 42/42 | 42/42 | 15,017 | 29,307 | 0/42 | +239 |
| Playwright vs keyboard | 42/42 | 36/42 | 2,476 | 1,164 | 1/36 | +1,701 |
| Enrollment | 42/42 | 40/42 | 3,394 | 2,131 | 8/40 | +259 |

These rates include teardown and the time spent on failed attempts. The last two columns use only identical successful submissions. Positive gaps mean OwnDesk took longer. The first four rows summarize the same six tasks. The last four rows are separate probes. The tools row compares Playwright on OwnDesk with keyboard input on T3OS. Queue timing includes waiting for a free client worker.

### Where the difference appeared

The table splits **mean** time differences on paired successes into consecutive intervals. Values are OwnDesk minus T3OS in milliseconds. Each row adds up before rounding. This gives a timing breakdown without assigning an exact causal effect to individual code changes. A few slow jobs can move the mean and leave the median nearly unchanged.

| Workload | Wait to start | Start to private screen | Screen to app ready | Ready to verified input | Remaining task | Total |
|---|---:|---:|---:|---:|---:|---:|
| Six tasks | +0 | +288 | +8 | -70 | -212 | +15 |
| One active | +0 | +34 | +127 | -92 | -141 | -72 |
| Four active | +0 | +415 | -12 | -67 | -314 | +23 |
| Two saves | +0 | +270 | -112 | -52 | -39 | +67 |
| Chrome order and CSV | +0 | +284 | +99 | +15 | -20 | +377 |
| Chrome to editor | +0 | +336 | +148 | +96 | +198 | +778 |
| Unicode with decoy | +0 | +278 | -67 | -366 | -1,394 | -1,548 |
| Editor recovery | +0 | +269 | +79 | -40 | +3 | +311 |
| Synthetic return visit | +0 | +286 | -106 | -87 | -72 | +20 |
| Queued editor | +232 | +270 | -115 | -40 | -46 | +301 |
| Playwright vs keyboard | +0 | +306 | +814 | -6 | +170 | +1,284 |

### Throughput on each host

These rates count correct jobs per hour including cleanup. Each row uses the same VM and CPU set for both stacks. A single timeout can change a small sample substantially.

| Seed | Mixed OwnDesk | Mixed T3OS | Queue OwnDesk | Queue T3OS |
|---|---:|---:|---:|---:|
| 18501 | 3,375 | 2,836 | 7,798 | 8,676 |
| 18502 | 4,770 | 2,598 | 9,287 | 10,324 |
| 18503 | 5,308 | 1,940 | 10,266 | 10,607 |
| 18504 | 3,378 | 3,312 | 7,656 | 9,613 |
| 18505 | 4,260 | 2,786 | 8,400 | 10,402 |
| 18506 | 3,928 | 1,975 | 7,575 | 8,872 |

## The laptop

We alternated the original XPS release `4d331a7` and the installed release in four blocks with identical task values in each block. Odd blocks used original, new keyboard helpers, then new PyAutoGUI. Even blocks reversed that order. Every task opened a fresh private desktop and used a blank profile. The regular browser profile was on disk in all three arms. The test checked both versions of a saved note or the exact downloaded CSV. All 24 attempts passed. Both paths finished sooner than the original in all four editor pairs. Chrome finished sooner in three of four pairs on both paths. On seed 93 it took 7.427 s with the new keyboard helpers, 6.523 s with PyAutoGUI and 6.486 s on the original.

| Median elapsed time | Original XFCE | Openbox with PyAutoGUI | Openbox with key and type_text |
|---|---:|---:|---:|
| Editor private screen | 1.627 s | 0.645 s | 0.526 s |
| Editor second verified save | 2.814 s | 0.973 s | 0.746 s |
| Editor through cleanup | 3.256 s | 1.243 s | 0.968 s |
| Chrome private screen | 1.522 s | 0.603 s | 0.518 s |
| Chrome verified order and CSV | 6.435 s | 6.034 s | 5.422 s |
| Chrome through cleanup | 7.422 s | 6.523 s | 5.798 s |

[Raw XPS trials](../bench/cloud-paired/evidence/xps/final.jsonl) and [checker](../bench/cloud-paired/xps_report.py). Medians average the middle two observations. The keyboard path cut median time to a verified result by 73.5% on the editor and 15.7% on Chrome. The [earlier trials on 7cda3d9](../bench/cloud-paired/evidence/xps/paired.jsonl) and [on 33eb850](../bench/cloud-paired/evidence/xps/guard.jsonl) also passed all 24 tasks. Original Chrome medians ranged from 6.44 to 9.70 seconds across series, so avoid attributing differences between series to a single patch. Four blocks on one busy computer cannot rank the new input methods reliably. T3OS itself did not run on the laptop during these trials.

In two [agent click tests](../bench/cloud-paired/click_replay.py), clean Chrome sessions with Playwright took 5.07 s and 4.90 s to reach a rendered button. We alternated PyAutoGUI clicks on a colored area detected in the screenshot with Playwright role locators. We switched tabs midway through each session and asked the helper for the original tab again. The page received exactly 40 trusted, focused, visible clicks. Median MCP request through confirmation was 40 ms for 20 pointer clicks and 77 ms for 20 locator clicks. Maximums were 130 ms and 219 ms. Both [current](../bench/cloud-paired/evidence/xps/clicks.jsonl) and [earlier](../bench/cloud-paired/evidence/xps/guard-clicks.jsonl) records cover synthetic local agent input. We did not reproduce the reported human click issue over the network or test production login reliability.

### Reusing the same agent and browser

For related steps in one task, keep using the same thread. The [order sequences](../bench/cloud-paired/evidence/xps/orders.jsonl) used two fresh sessions per method, reversing the order on the second block. We verified all 20 submissions and downloads against distinct synthetic order values. The first order includes desktop and browser startup. The next four each include navigation, input, submission and a verified download. The warm medians use eight jobs per method.

| Method | First order | Later order |
|---|---:|---:|
| Launch Chrome and use keyboard helpers | 6.073 s | 0.681 s |
| Call `browser()` and use Playwright | 5.887 s | 0.449 s |

All 16 subsequent orders finished sooner than their own session's first order. This comparison only measures reuse within a trusted task on the XPS. Every unrelated VM queue job still starts with its own identity and desktop.

### Storage and Chrome settings

An experiment on `070bd2b` alternated fresh profiles on disk and tmpfs, with the same Chrome flags and saved CSV checks. All 12 attempts passed. The temporary profile was faster in six of six pairs, with a median of 3.90 seconds versus 5.18 seconds. [Profile measurements](../bench/cloud-paired/evidence/xps/storage.jsonl) supported an opt-in temporary profile. The prototype used a direct Chrome command with a copied synthetic Preferences file. The product adds a free-space check and cache limits. Its [two-profile check](../bench/cloud-paired/evidence/xps/live-profiles.jsonl) and [temporary download](../bench/cloud-paired/evidence/xps/live-temporary.jsonl) passed on 7cda3d9. We [rechecked both, plus the Tk window and regular Chrome downloads](../bench/cloud-paired/evidence/xps/acceptance.jsonl), on the deployed build. A [four-way flag trial](../bench/cloud-paired/evidence/xps/flags.jsonl) did not identify a consistent winner over the existing flags. The regular profile, accessibility settings and GPU policy stay unchanged.

## What costs time

- **Getting a desktop.** [T3OS's space daemon](https://github.com/pingdotgg/t3os/blob/808d72338a3f6459b57f8f6be5b9ac6f38ce233f/stick/root/usr/local/bin/t3os-space) already runs before the trial. It waits for an X socket, then starts the window manager and panel. OwnDesk allocates a systemd service, reserves the display, starts a private X server and filtered D-Bus, checks Openbox, verifies the lease and joins the worker to the service. The Openbox session now keeps the X server initialized between its probe and window manager launch. The allocator reads activation state under the same lock it uses to publish the lease. The private-screen milestones have different guarantees. The independent task graders check the same saved results.
- **Input.** The supervisor now imports Python and Xlib while allocating the desktop, before it receives the private environment or agent code. The Openbox worker reuses its X connection for simple keyboard input, serializes launches with stop and checks the active unit and lease before each batch. Uncertain states fall back to the existing guard. When the first input after a direct launch is a shortcut, it gets 50 ms for cursor restoration. The foreground window must stay the same and the final keyboard focus must belong to it or a child control. The check aborts before sending a shortcut to an unrelated target. Clipboard paste gets extra settling time after observed empty saves. The delay cannot guarantee delivery. Verify the destination before retrying.
- **Turnover.** The allocator now uses fewer subprocesses. The launcher shares Python with bus and profile preparation. Stop rechecks applications sooner and retains the full grace period for Chrome and recordings. OwnDesk still scans for escaped processes and checks ownership before reusing a display. A cold queue includes this work for every submission.
- **Browser control.** The tools probe starts Playwright and its Node driver on OwnDesk. T3OS uses desktop keys. For simple jobs OwnDesk agents can launch Chrome directly and use keyboard commands. DOM inspection, debugging endpoint validation and Playwright remain available when needed.

These observations identify actual differences in execution. They cannot allocate an exact share of the timing gap to each change. Multiple changes landed together.

## Earlier runs and regressions

Every run remains in the [archive](../bench/cloud-paired/evidence), including unsuccessful ones. The columns count exact mixed-task successes. Runner performance and the control varied between campaigns. A difference between rows cannot isolate the effect of a single patch.

| Build and run | OwnDesk | T3OS | What changed next |
|---|---:|---:|---|
| [280023e](https://github.com/imraghavojha/owndesk/actions/runs/51912846113) | 80/84 | 74/84 | Four empty saves after paste. Tested a lighter XTest input path. |
| [2aa10fa](https://github.com/imraghavojha/owndesk/actions/runs/51913238168) | 81/84 | 79/84 | Three more empty saves. Added time for asynchronous clipboard consumption. |
| [070bd2b](https://github.com/imraghavojha/owndesk/actions/runs/51914115289) | 252/252 | 231/252 | OwnDesk finished sooner on 99 of 231 shared successes. T3OS led queued jobs 9,760 to 8,457 per hour. |
| [ea0a1d4](https://github.com/imraghavojha/owndesk/actions/runs/51914826648) | 84/84 | 75/84 | Timed PyAutoGUI jobs passed. A separate Tk window wait failed. Added an XRes fallback for missing window PIDs. |
| [7cda3d9](https://github.com/imraghavojha/owndesk/actions/runs/51915385711) | 250/252 | 214/252 | Two recovery saves were in the wrong order. Added the first-shortcut check and reduced repeated startup work. |
| [33eb850](https://github.com/imraghavojha/owndesk/actions/runs/51916683295) | 248/252 | 228/252 | Four shortcut guards stopped before writing on seeds 18502 and 18506. The final guard checks the active window and its child controls. |

In the 7cda3d9 run both bad files had the correct size. Their digests matched a newline, quantity and original text in that order. The original text should have come first. Both were four-job batches, seeds 18504 and 18505. The next two runs reused all six seeds with balanced arm order. A focus change within GTK is one possible reason for the later guard errors. The original logs do not identify the exact child window. The record proves the resulting text order. Cursor restoration is a possible explanation. We did not trace GTK event handling.

The isolated Openbox test also failed once on a focus change on this laptop. Five of twelve diagnostic launches failed to focus the first test window before any shortcut. On a further failure the Tk window existed at 1×1, while the window manager's client list was empty. The harness now waits for the Openbox startup callback before launching its test windows. The installed service also waits for the callback before publishing readiness. All 24 fresh Xvfb runs then completed 24 verified switches each. This exercise uses the [standalone Xvfb test](../tests/openbox.sh) and does not establish the cause of a reported remote click failure.

## XPS deployment

The host uses the Openbox user-service override. XFCE remains the default for other installations. The original release `4d331a7` is retained for rollback. Installation verification, 23 doctor checks, desktop and MCP smoke checks, cleanup, 61 unit tests and the remaining local suite passed. The pool was empty at the final check with capacity four. T3 Code and the host stayed up. One running MCP client was still pinned to the old executable at verification time. Reconnecting that client picks up the installed release. The service change applies to newly started desktops.

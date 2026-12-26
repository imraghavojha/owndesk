# OwnDesk and T3OS on a two-core laptop

**[The deployed upgrade and the latest paired VM results](desktop-manager.md)** supersede the speed and deployment notes here. This page records earlier experiments and the feature comparison.

25–26 December 2026, Chicago time · [OwnDesk baseline 78da6b0](https://github.com/imraghavojha/owndesk/tree/78da6b070d661f483a5c88e9487ad74b8fea357c) · owndesk-xps 8aeb59e · [T3OS alpha 0.0.6](https://github.com/pingdotgg/t3os/releases/tag/v0.0.6) ([808d723](https://github.com/pingdotgg/t3os/tree/808d72338a3f6459b57f8f6be5b9ac6f38ce233f))

**The relevant outcome is correct unattended work per hour.** Both stacks provide private desktops. Source inspection establishes which mechanisms exist. It cannot rank production reliability, throughput or cost per successful task. Saved session support has synthetic checks only. The owner has never used it in production. Takeover has no weight in this evaluation. Hardware-specific policies belong to the XPS comparison.

The two projects overlap at the desktop. Above it, [T3OS](https://github.com/pingdotgg/t3os/blob/v0.0.6/README.md) provisions a dedicated Ubuntu 26.04 Server PC from a USB installer that erases the target. [OwnDesk](../README.md) installs per user on an existing Ubuntu 24.04-class system. The separate **owndesk-xps** project supplies machine policy, jobs and deployment. The local mode named `t3os` belongs to that project. T3 Code can orchestrate both systems.

## Earlier measurements with the 40 ms Openbox candidate

**For this earlier mixed workload, the Openbox candidate completed more correct jobs per hour. T3OS usually finished an individual successful job sooner.** These are scripted MCP replays on disposable Ubuntu 24.04 GitHub Actions VMs, with no model or remote viewer in the timing loop. The Codex cloud sessions developed and ran the tests. The VMs exercised the desktop components, not the USB installer or the entire OS. Rates apply only to the measured task mix, concurrency and deadlines.

### Earlier three-way comparison on six VMs

Each VM ran the same six workflows on three stacks in one of the six possible orders. Each workflow had one, two and four simultaneous submissions, yielding 42 jobs per VM per stack. The [candidate](https://github.com/imraghavojha/owndesk/commit/aa977b449ae7e1b24a9d75cc0617f19539c967a8) combines a 40 ms PyAutoGUI pause with [opt-in Openbox](xps.md#try-an-agent-desktop-with-openbox) and noninteractive window switching. The [archived results](https://github.com/imraghavojha/owndesk/tree/fcc42e4bf782fd68010edfa335532d18654d9838/bench/cloud-paired/results/51908779387) and [raw records](https://github.com/imraghavojha/owndesk/tree/fcc42e4bf782fd68010edfa335532d18654d9838/bench/cloud-paired/raw/51908779387) preserve every arm. A failure on any arm makes its [workflow job](https://github.com/imraghavojha/owndesk/actions/runs/51908779387) red.

| Measured outcome | Original OwnDesk | OwnDesk candidate | T3OS |
|---|---:|---:|---:|
| Correct jobs | 252/252 | 252/252 | 234/252 |
| Correct jobs/hour | 2,810 | 4,266 | 3,279 |
| Correct jobs/hour, including teardown | 2,466 | 3,584 | 2,627 |
| Median private screen | 1.469 s | 0.541 s | 0.217 s |
| Median correct completion | 3.124 s | 1.971 s | 1.431 s |
| All-attempt completion p95 | 5.925 s | 3.986 s | Unreached |
| CPU seconds per correct job | 1.84 | 1.24 | 1.26 |
| Median proportional memory after four browser form jobs | 1,291 MiB | 1,158 MiB | 1,352 MiB |

The candidate won the mixed-workload throughput comparison on all six VMs. It was 51.8% ahead of original OwnDesk and 30.1% ahead of T3OS. It finished sooner on 250 of 252 matched successes against original OwnDesk, but just 44 of 234 against T3OS. The overall rate reflects failed tasks and the time spent waiting for them. T3OS missed nine return visits, three browser forms, three recovery saves, two Unicode tasks and one browser-to-editor transfer. Excluding the synthetic return visit entirely leaves 4,245 versus 3,720 correct jobs/hour for the candidate and T3OS.

| Workload | Candidate | T3OS | Interpretation |
|---|---:|---:|---|
| Single active desktop | 2,766/h | 3,347/h | Both passed 36/36. T3OS remained faster before teardown. |
| Two active desktops | 4,040/h | 2,655/h | 72/72 versus 64/72 passed. |
| Four active desktops | 5,100/h | 3,672/h | 144/144 versus 134/144 passed. |
| Separate queued editor workload | 5,845/h | 10,605/h | Both passed 126/126. T3OS cleared this backlog much faster. |

**Choice for the branch.** Retain XFCE as the compatibility default. Enable the 40 ms input pause in each worker. In the [separate 12-VM pacing test](https://github.com/imraghavojha/owndesk/tree/2db8b2b78715f536067c3dffabaa6f3eed2cc9e4/bench/cloud-paired/results/51905742806), the two XFCE versions both passed 504/504. Throughput rose 11.1% from 2,617 to 2,908 correct jobs/hour and 9.3% with teardown. The change won on 11 of 12 VMs. Use Openbox for an agent pool after checking its actual applications and shortcuts. The next speed targets are cold start and queued editor turnover. Retain exact checks for input, downloads, focus and isolation.

The three timed versions were benchmark-specific commits. The combined checkout also includes operations and clipboard changes and has its own local tests. Control results varied substantially across VM groups. Compare controls within a run. A prewritten task on loopback says little about production auth, WAN conditions, model cost, or takeover latency.

### Evidence and caveats

* The [cloud report](https://github.com/imraghavojha/owndesk/blob/67fe9ef2d5572f022b5e2ec6bb9528f4763f912f/bench/cloud-paired/REPORT.md) includes all four comparison rounds. Local verification reproduced the tables, checked 12 campaigns and 54 seed jobs, and passed all 15 harness tests. The archive retains 36 jobs marked failed. See the [supplement](https://github.com/imraghavojha/owndesk/blob/67fe9ef2d5572f022b5e2ec6bb9528f4763f912f/bench/cloud-paired/SUPPLEMENT.md) for the CSV grader correction, 288 unusable optional foreground observations and one enrollment timing discrepancy. The affected foreground probes provide no evidence about focus.
* The earlier four-browser timeout remains unexplained after 132 successful unperturbed restarts. Closing a browser reproduced a process-count drop. Covering the observed pixel could cause a timeout even with correct field content. Independently verify the field, the saved value and the frame before attributing the fault to a missed key.
* All six workflows passed on the [operations commit](https://github.com/imraghavojha/owndesk/commit/cb0776a02f97b4c09cf6d043eabcc78b4c30a18f). The [installed suite](https://github.com/imraghavojha/owndesk/actions/runs/51910256853) covered real loopback SSH, upgrade, rollback, smoke, lease observation and live client protection. The other suites covered [unit and integration tests](https://github.com/imraghavojha/owndesk/actions/runs/51910254692), [profile migration](https://github.com/imraghavojha/owndesk/actions/runs/51910261584), [isolation](https://github.com/imraghavojha/owndesk/actions/runs/51910259361), [faults](https://github.com/imraghavojha/owndesk/actions/runs/51910263928) and [soak tests](https://github.com/imraghavojha/owndesk/actions/runs/51910254355). The Tailscale check used synthetic daemon responses. There was no live tailnet outage or production account trial.
* The [integrated code](../bin/agent-desktop) passed the local full suite, including 50 unit tests, the real clipboard delay case and 24 rapid Openbox focus changes. The XPS host stayed on its previously installed release. The current and rollback sources matched their original Git revisions. Three local monitor checks left lease timestamps unchanged. A later check took 304–418 ms per snapshot after changing the journal query to filter indexed failure codes first.

## Earlier measurements

**T3OS finished sooner in every pair where both stacks passed the local input replay.** In the [same-guest experiment](../bench/paired/README.md), all six native tasks passed on each stack. Median completion was 1.52 s on T3OS against 5.42 s on stock OwnDesk. Chrome passed 3/6 on T3OS and 4/6 on OwnDesk. Only three Chrome pairs had two successes. Both stacks missed focus events and T3OS occasionally dropped leading characters. The sample cannot establish a browser reliability advantage.

Switching OwnDesk to Openbox reduced paired native task time by a median 33%. At equal resolution it still took 3.51 s versus 1.66 s on T3OS. The largest measurable delay is before the first confirmed input. Prioritize time to a ready application, then input delivery. Preserve the queue and idle reaper. A short startup time that loses the beginning of the first value fails the task.

These are real desktop tools driven by scripts on a shared, I/O-constrained XPS. They exclude model latency, reconnects to third-party accounts and fresh host provisioning. The installed OwnDesk revision 4d331a7 has the same Git tree as 78da6b0. No upstream installer was applied to the host. The capability table describes the original revisions, before the experiments below.

### Eight cloud VMs, stock versions

The [baseline run](https://github.com/imraghavojha/owndesk/actions/runs/51904649021) used separate accounts in fresh Ubuntu 24.04 runners with two CPU cores, a 6 GiB limit and no swap per test slice. Each VM ran both pinned stacks in balanced order. A deterministic MCP client submitted six tasks at widths 1, 2 and 4. Each outcome required independent evidence from the app, server or saved file. A failed task also fails its workflow job. All eight VMs produced both arms. See the [protocol](https://github.com/imraghavojha/owndesk/blob/687550c3a5d1c63683ac62c75d06720bcadd51f3/bench/cloud-paired/PROTOCOL.md), [raw trials](https://github.com/imraghavojha/owndesk/tree/687550c3a5d1c63683ac62c75d06720bcadd51f3/bench/cloud-paired/raw/51904649021) and [computed tables](https://github.com/imraghavojha/owndesk/tree/687550c3a5d1c63683ac62c75d06720bcadd51f3/bench/cloud-paired/results/51904649021).

| Outcome | OwnDesk 78da6b0 | T3OS 0.0.6 |
|---|---:|---:|
| Correct primary tasks | 336/336 | 313/336 |
| Median time to private screen | 1.406 s | 0.214 s |
| Median first verified input, when reached | 2.419 s | 1.087 s |
| Median correct completion | 3.038 s | 1.379 s |
| 95th percentile completion across all attempts | 6.064 s | Unreached |
| CPU seconds per correct task | 1.80 | 1.22 |
| Correct tasks/hour, excluding stop | 2,856 | 3,304 |
| Correct tasks/hour, including stop | 2,511 | 2,710 |
| Separate bounded backlog test | 168/168 | 168/168 |
| Correct backlog jobs/hour | 3,418 | 9,838 |

These rates divide successes by summed batch wall time, including failures, then scale to one hour. They exclude model inference, provisioning and deliberate idle. T3OS was faster on six of eight VMs before teardown. Its completion rate fell below 95%, so it has no finite all-attempt p95. Neither arm had an OOM kill.

| Task | OwnDesk correct | T3OS correct | Median correct completion, OwnDesk / T3OS |
|---|---:|---:|---:|
| Edit and save | 56/56 | 56/56 | 2.58 / 0.85 s |
| Chrome form with verified CSV | 56/56 | 50/56 | 4.34 / 2.25 s |
| Copy browser receipt to editor | 56/56 | 51/56 | 4.35 / 2.45 s |
| Switch editors and write Unicode | 56/56 | 52/56 | 3.41 / 3.23 s |
| Recover after editor exit | 56/56 | 54/56 | 2.83 / 1.05 s |
| Return after desktop teardown | 56/56 | 50/56 | 3.37 / 1.89 s |

**Where OwnDesk earned credit.** More submissions reached their exact target state, particularly browser downloads and second visits. Across the full synthetic sign-in cycle, including enrollment and stops, OwnDesk verified 1,278 visits/hour against 1,126. The test allowed re-entry on a missing cookie. It proves neither real account longevity nor safe unattended handling of MFA. The same-machine SSH pilot exposed a separate deployment gap. A plain client failed on OwnDesk outside the delegated cgroup. T3OS worked in both placements.

**Where T3OS earned credit.** Lower CPU cost and private screen setup latency carried through to faster short jobs. Its median idle desktop footprint was 141 MiB against 164 MiB in the separate idle workload. Equal backlogs drained substantially sooner. This is distinct from admission policy. With two occupied OwnDesk slots, the third caller waited and later finished in all eight tests. T3OS had room for another screen and admitted it immediately. A cap protects a small host, while spare capacity can improve throughput.

## Where the differences matter

| Workflow | OwnDesk and the XPS | T3OS 0.0.6 | What to verify |
|---|---|---|---|
| Prepare a spare PC | Manual packages, Chrome, Rust build, user services and client registration. XPS setup is separate. | [Agent playbook](https://github.com/pingdotgg/t3os/blob/v0.0.6/setup/PLAYBOOK.md), install media, first boot, pairing and [VM install test](https://github.com/pingdotgg/t3os/blob/v0.0.6/tests/vm-install.sh). | **T3OS** for repeatable new hosts. |
| Keep a working laptop | Existing OS and files stay in place. The XPS can return to GNOME, balanced power and lid suspend. | Dedicated headless PC. Upstream lists laptops and older PCs as untested. | **OwnDesk + XPS** for a dual-use machine. |
| Start a GUI | On-demand TigerVNC, XFCE, private X authority, D-Bus, XDG paths, temp files and clipboard. Waits for the desktop and launcher to become ready. | On-demand Xvnc, Openbox and tint2, plus an always-available main screen. [Session daemon](https://github.com/pingdotgg/t3os/blob/v0.0.6/stick/root/usr/local/bin/t3os-space) owns screen lifetime. | **Both** separate cursors and screens. OwnDesk scopes more app state. T3OS makes live screens easier to find. |
| Give an agent a task | One [persistent Python tool](../mcp/tool.json) combines Playwright, native accessibility, screenshots and multi-step actions. Requires Python knowledge and a supervisor. | [Twelve named actions](https://github.com/pingdotgg/t3os/blob/v0.0.6/stick/root/usr/local/lib/t3os/desktop_mcp.py) include window listing, input and screenshots. Standard-library Python server with external tools. | Compare completion, tool calls, tokens, errors and recovery under a common model. |
| Route a shell command | Explicit [open and env commands](../bin/agent-desktop). Codex, Claude and an OpenCode wrapper. Outside T3 Code the caller supplies an ID. | [Agent shell hooks](https://github.com/pingdotgg/t3os/blob/v0.0.6/stick/root/usr/local/lib/t3os/agent-shell.sh) route Claude and Codex sessions after first screen use. Handles nested agents and explicit display overrides. | **T3OS** for convenience. OwnDesk's explicit launcher also carries the app-specific environment and resource limits. |
| Return to a website | [Seed a new profile](../lib/chrome-seed.py) from a stopped login profile. Thread changes stay separate. Downloads survive stop. Idle profiles can be pruned. | Private Chrome profiles are deleted when the space is destroyed. [Upstream lists persistent sign-in as unresolved](https://github.com/pingdotgg/t3os/blob/v0.0.6/docs/why.md#not-solved-yet). | Measure successful return visits, session expiry and cross-thread leakage. Isolate login-dependent tests. |
| Watch, intervene and resume | [Loopback noVNC](../lib/handoff.sh), recording, explicit release and guarded input. Closing the tab leaves the pause in force. View-only is a viewer preference. | [Main viewer with a screen menu](https://github.com/pingdotgg/t3os/blob/v0.0.6/docs/daily-use.md#watch-an-agent), Tailscale and SSH fallback. Watching can continue while the agent works. No equivalent release gate found in desktop MCP. | Neither interaction is a priority. Monitor progress and stalled jobs without a viewer. |
| Survive a failure | [Supervisor](../mcp/front.rs) can replace a timed-out worker while keeping apps alive. A 30-minute lease and locks protect active calls and pending takeovers during reclamation. | Connection close destroys the space. A restarted daemon clears old screens. The next tool reports a replacement screen. | Count recovered in-flight tasks and time to reclaim resources. Neither restores unsaved windows after a desktop is destroyed. |
| Manage contention | [Pool](../systemd/agent-desktops.slice) limited to 5 GiB. [Each desktop](../systemd/agent-desktop@.service) has a 2 GiB soft threshold and 2.75 GiB ceiling. Queue, idle reclamation and configurable admission cap. | Up to 40 screen numbers, [6 GiB RAM and 1 GiB swap per screen slice](https://github.com/pingdotgg/t3os/blob/v0.0.6/stick/root/etc/systemd/user/t3os-space-.slice.d/90-limit.conf). Shell-launched processes can live outside that slice. | The limits reflect this XPS configuration. **T3OS** explicitly bounds swap per screen. Neither number establishes usable concurrency. |
| Keep a server or build alive | XPS `agent-job` supplies named jobs, wait, result, logs and cleanup. | Documents systemd-run and tmux. [No dedicated job manager](https://github.com/pingdotgg/t3os/blob/v0.0.6/docs/why.md#not-solved-yet). | **XPS host**. Package the existing helper for other hosts. |
| Diagnose remotely | Mode status, logs, separate checks and detailed [verification harness](verification.md). Some CLI queries start or renew a desktop. | [Doctor](https://github.com/pingdotgg/t3os/blob/v0.0.6/bin/t3os-doctor) covers local and SSH checks, JSON, masked reports, client registration, real browser input and filesystem limits. | **T3OS** for live operations. **OwnDesk** for published desktop-level timing, memory and failure records. |
| Handle a full disk | Shared filesystem here. Profile and cache cleanup [excludes saved evidence](../lib/prune.py). [Installer](../install.sh) retains old versions. | [Storage setup](https://github.com/pingdotgg/t3os/blob/v0.0.6/stick/root/usr/local/lib/t3os/storage.sh) keeps repos and caches together on reflink-capable XFS and isolates T3 data when space permits. Doctor checks mounts and free space. | **T3OS** for containing growth. Adopt monitoring immediately. Separate volumes belong in a future fresh-host design. |
| Recover network and host | Verified mode changes, remote-service checks, logged sudo, pre-change backups and explicit restart policy. | [Network watchdog](https://github.com/pingdotgg/t3os/blob/v0.0.6/stick/root/usr/local/sbin/net-watchdog) retries connectivity, distinguishes Tailscale states and escalates repairs. Also configures hardware and panic recovery. | **T3OS** for unattended availability. XPS needs NetworkManager-aware checks and operator-controlled recovery. |
| Upgrade and undo | Versioned selector, installation locks, manual [rollback](xps.md#roll-back-or-uninstall). Optional XPS sync tests and defers when busy. | [Change history, backups and operator-approved updates](https://github.com/pingdotgg/t3os/blob/v0.0.6/UPDATING.md). No complete system rollback. | **OwnDesk** has a useful runtime rollback unit. **T3OS** explains machine changes better. Neither supplies full data recovery. |

### Trust and exposure

Both systems assume trusted agents. A separate display does not prevent a process running as the same user from reading files. This XPS also grants passwordless sudo. OwnDesk's [worker signal restriction](../mcp/worker.py) on supported kernels helps avoid accidental cross-desktop kills. It does not constrain independent shell access. A copied login profile increases the number of places an account is available.

[Upstream's security guide](https://github.com/pingdotgg/t3os/blob/v0.0.6/docs/security.md) explains its firewall, LAN trust and shared VNC password. OwnDesk normally keeps RFB on a private Unix socket and starts a loopback bridge during handoff. Keep those defaults. Document what the local host actually exposes before offering remote links. Do not copy machine-wide sandbox relaxations, broad LAN trust, default credential transfer or automatic reboot policy onto a dual-use laptop.

## XPS snapshot before cleanup

Historical snapshot, rounded. Before cleanup, available space independently rose to 29 GiB. Retiring 13 unreferenced builds and two unused generated test environments recovered about 3.3 GiB, bringing it to 32 GiB before lab setup. The active release, previous release, profiles and evidence were kept.

| Observation | Consequence |
|---|---|
| 7.6 GiB RAM, two cores. Active headless cap 4, work cap 1. Pool swap limit reported as unlimited. | The cap admits work. It cannot guarantee that four busy Chrome sessions will stay responsive. |
| Root and home share ext4. About 1.1 GiB available to the user, 99% used according to df. Inodes 19% used. | T3OS's disk check would fail at 90%. Free blocks are the immediate concern. This is a comparison against its rule, not a doctor run. |
| 15 completed OwnDesk installs occupy 3.28 GiB. The newest two occupy 0.37 GiB. The other 13 occupy 2.90 GiB. | Even if every older version were removable, available space would only reach roughly 4 GiB. Inventory other large categories too. |
| Playwright browser cache 2.7 GiB, system journal 1.7 GiB, T3 userdata 2.2 GiB. | These are occupied bytes, not a deletion list. Check browser version ownership and journal retention separately. Protect the database, downloads, evidence and profiles. |
| 65,536 inotify watches and 128 instances versus [upstream's 524,288 and 1,024](https://github.com/pingdotgg/t3os/blob/v0.0.6/stick/root/etc/sysctl.d/90-t3os.conf). | Measure usage under parallel dev servers. No exhaustion was established. The memory-map limit already matches upstream. |
| Desktop reaper active. Hourly OwnDesk sync timer installed, disabled and inactive. Installed code matches the checkout. | Distinguish policy, current state and drift. A deliberately manual update policy should be healthy. |

To reproduce, check `t3os-mode status`, `t3os-desktops-cap show`, `df -h`, `df -i`, `systemctl --user show agent-desktops.slice` and user timer states. Measure allocated bytes with `du -s -B1` across completed, non-symlink release directories. Here the newest two by modification time include the current version. Age alone cannot identify a verified rollback or prove a version is unused.

## What changed after the comparison

The [operations guide](operations.md) covers deployment and recovery. The local branch adds the following features. A host running an earlier release still needs an explicit upgrade when its desktops are idle.

| Area | What the branch provides | Remaining limits |
|---|---|---|
| Installation | Preflight and dry run, explicit client selection, verified activation, fallback and rollback. Playwright starts its driver during the build. | The operator supplies Ubuntu packages and runs the selected registration. No disk imaging, repartitioning or OS rollback. |
| Diagnosis | `doctor --report` returns stable checks without host details. `smoke --json` tests the actual tool on a fresh unseeded desktop. | Smoke needs a free slot. It verifies the control path, while real website workflows require separate checks. |
| Remote monitoring | `monitor --ssh HOST --json` reports waiting callers, starting units, readiness, lease age, pressure indicators, storage and failure categories. | Requires working SSH and the new remote command. A lease is evidence of activity, not proof of task progress. |
| Storage | `gc` previews verified old releases. Explicit apply respects live clients, selectors, pins, unknown trees and locks. | Older unsealed installs are preserved. Shared storage can still fill up. No automatic partition changes. |
| Shell | `scope` and `mcp` handle the SSH cgroup boundary. `shell` checks the selected existing display, X authority, private bus and workspace. | Shared Unix permissions still apply. Use separate VMs for untrusted jobs. |
| Network | Checks for usable routes, name resolution, SSH and optional Tailscale with bounded retry. | No automatic resets or service restarts. Live tailnet outages have not been exercised. |
| Documentation | Existing-host setup, redacted triage, commands for recovery and evidence for both stacks. | A fresh-machine image and first-boot provisioning remain outside this project. |

The original XPS caps are unchanged. Queueing and idle reclamation remain useful on small machines. Keep reporting queue age and the first independently verified effect. Avoid tuning capacity from CPU count alone. The viewer stays available for compatibility and receives no benchmark credit.

### Input and startup changes

The installer and the input helper address two observed failure modes. Importing Playwright on the minimal Ubuntu guest worked even though its driver lacked `libatomic.so.1`. On the XPS, temporary clipboard ownership failed twice during setup. The helper now allows a bounded startup delay and rejects an empty owner before sending keys. The delayed-owner test recreates one possible cause. The original click failure was outside the timed protocol.

The [local click test](../bench/paired/README.md#do-clicks-reach-chrome) measured trusted Chrome events under MCP. OwnDesk received all 48 immediate clicks. T3OS missed the first event in three of four runs. With one second between the page signal and the first input, both completed every run. There is no evidence here attributing an unresponsive remote viewer to Playwright.

The [original six-VM Openbox trial](https://github.com/imraghavojha/owndesk/tree/4d58c79a846f561de566303c335fbc327a2de4ac/bench/cloud-paired/results/51906806551) combined faster worker input with Openbox. Only 207/252 tasks passed against 252/252 on stock XFCE. All 42 window switches failed before text entry. The original count includes two failed recovery saves and one CSV observation affected by a file-rename race in the grader. Keeping those results avoids selectively rerunning failures.

A local reproduction used two Mousepad processes under Xvfb, PyAutoGUI and a 40 ms post-action pause. Four sets of 24 rapid Alt+Tab chords missed 10, 7, 6 and 4 switches on stock Openbox. The same four sets missed none when the private session committed the switch on Tab. The [regression test](../tests/openbox.sh) exercises two Tk windows without a real project or profile.

## How to decide performance claims

The [historical XPS study](benchmark.md) recorded 27/30 passes for both the single Python tool and the earlier one-action design. Median input fell from 604k to 197k tokens and calls from 27 to 9. Those were internal alternatives. The raw trials are unavailable. The [rc.3 VM comparison](round2.md#desktop-results) measured 97.6 MiB for one fresh idle desktop and 1,602.1 MiB for four fresh Chrome desktops, using whole-pool proportional memory in the original-main comparison. These are different workloads and earlier builds. The [four-returning-desktop timeout](round2.md#unresolved-issue-on-four-returning-desktops) left the final field value unknown.

T3OS's author describes fewer machine errors compared with Macs in the [launch README](https://github.com/pingdotgg/t3os/blob/v0.0.6/README.md). That baseline provides no speed, memory or task-success comparison with OwnDesk. A screen-number limit is also a poor proxy for capacity.

For broader product claims, extend the disposable-machine tests in two directions.

1. **Product experience.** Use one common client such as Codex, the same model and effort, identical tasks and budgets, and each project's normal tools. Adapt the [existing fixtures and outcome graders](../bench/README.md). Include a web form, CSV download, native dialog, Unicode input, interrupted client and a return visit with synthetic login. Report unsupported features separately from failed attempts. Record human interventions.
2. **Runtime cost.** Fix CPU, RAM, swap, storage, resolution, Chrome build, network fixture and app versions. Alternate order. Run 1, 2 and 4 sessions, fresh and returning where supported, at least 20 independent batches per condition. Include the always-on viewer, helper processes and external shell children. Record baseline and incremental memory, CPU, swap, queue time, time to first verified input, p50/p95 completion, screenshot bytes, tokens per success, timeouts and failed starts. Keep every attempted run in the accounting.

For the known timeout, capture the focused window, target field, key event, DOM value, paint acknowledgment and pressure counters on the same clock. Read back before retrying. That separates a lost key from a late repaint or a broken observer. Any wrong-thread action, leaked synthetic login or input during exclusive takeover blocks adoption. Publish failures alongside medians.

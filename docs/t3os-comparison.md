# OwnDesk and T3OS on a two-core laptop

25 December 2026, Chicago time · [OwnDesk 78da6b0](https://github.com/imraghavojha/owndesk/tree/78da6b070d661f483a5c88e9487ad74b8fea357c) · owndesk-xps 8aeb59e · [T3OS alpha 0.0.6](https://github.com/pingdotgg/t3os/releases/tag/v0.0.6) ([808d723](https://github.com/pingdotgg/t3os/tree/808d72338a3f6459b57f8f6be5b9ac6f38ce233f))

**The relevant outcome is correct unattended work per hour.** Both stacks provide private desktops. Source inspection establishes which mechanisms exist. It cannot rank production reliability, throughput or cost per successful task. Saved session support has synthetic checks only. The owner has never used it in production. Takeover has no weight in this evaluation. Hardware-specific policies belong to the XPS comparison.

The two projects overlap at the desktop. Above it, [T3OS](https://github.com/pingdotgg/t3os/blob/v0.0.6/README.md) provisions a dedicated Ubuntu 26.04 Server PC from a USB installer that erases the target. [OwnDesk](../README.md) installs per user on an existing Ubuntu 24.04-class system. The separate **owndesk-xps** project supplies machine policy, jobs and deployment. The local mode named `t3os` belongs to that project. T3 Code can orchestrate both systems.

## What we measured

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

## What to build, in order

Effort estimates describe scope. Small means a focused command or test, medium spans multiple components, large needs new infrastructure or a new access model. Command names below are proposals.

### 1. Detect and contain disk pressure first

**OwnDesk and host, medium.** Start with a read-only `agent-desktop doctor`. Report free bytes and inodes once per filesystem, release footprint, selected revision, reaper, active slots, memory events, swap and outstanding handoffs. The XPS wrapper can add mode, T3 service, update policy, network and job health. Reuse the counters from [meter.py](../tests/verify/meter.py). Read state directly because `agent-desktop status` can start a desktop and refresh its lease.

Add a separate installer command to preview release retention. Preserve the selected version, last verified rollback, pins, incomplete or unfamiliar trees and anything in use. Include old MCP clients that have no active desktop. Use the installer and allocation locks, recheck references, and skip removal when ownership is uncertain. Show eligible bytes before any explicit cleanup. Keep this separate from profile pruning. Warn before large recordings, builds and upgrades when their expected writes would consume the reserve.

**Acceptance test.** A full temporary filesystem yields a failing disk result and a specific next action. The check creates no session, touches no lease and includes no private names or links in shared output. A held old supervisor, pending update, pinned release and login profile all survive a simulated cleanup. The rollback version still starts.

### 2. Make a failed task reproducible

**OwnDesk, small to medium.** Use the [T3OS doctor](https://github.com/pingdotgg/t3os/blob/v0.0.6/bin/t3os-doctor) pattern of stable check IDs, human-readable output, structured JSON and an allowlisted share mode. Include a local launch identifier and a path to the relevant logs on failure. [OwnDesk already collects app output](../lib/apps.py). Do not include raw logs, command lines, URLs, screenshots or environment values in shared reports.

Offer an explicit smoke check in an unseeded temporary profile. Launch the real desktop through each configured client, click a local page, verify its state, paste Unicode into a native control, read it back, save a download and verify teardown. Extend the [existing isolation suite](../tests/verify/isolation.py) with cases from the [0.0.6 fixes](https://github.com/pingdotgg/t3os/blob/v0.0.6/CHANGELOG.md) for stale displays, nested agents, Chrome aliases, decorated windows and interrupted sharing. Keep checks that add coverage after reviewing the existing tests.

**Acceptance test.** A working Claude registration cannot hide a broken Codex registration. A broken browser renderer fails even when the Chrome process is running. The smoke check cannot inherit the saved login. An unavailable slot returns busy without evicting work.

### 3. Provide remote, unattended health monitoring

**OwnDesk, medium.** Expose an SSH-friendly read-only JSON view of active slots, queue age, last successful action, desktop leases, memory and I/O stalls, failed launches and a reason for waiting. Show when a session last made progress. Give every check a bounded deadline. Skip UI and VNC work. Keep existing compatibility while evaluating whether the optional viewer is worth maintaining.

**Acceptance test.** A monitor cannot start or renew a desktop. Broken SSH, a healthy idle system, a queue blocked by busy desktops and a crashed worker give distinct results. Redacted output must exclude page titles, file paths, credentials and session IDs.

### 4. Make identity and setup explicit

**OwnDesk, medium.** Add a disposable profile option alongside today's seeded and returning profiles. Bind the choice to the desktop before the first launch. Never silently reuse a seeded desktop for a disposable request. Use disposable profiles for smoke checks, benchmarks and one-off sites. Explain that this reduces accidental account use while the Unix account remains shared.

Borrow the [setup playbook](https://github.com/pingdotgg/t3os/blob/v0.0.6/setup/PLAYBOOK.md) structure for an existing machine. Detect dependencies, preview changes, register only selected clients, verify an actual tool call and record the prior working release. Keep a short local history of staged, activated, verified, deferred and failed updates. Distinguish policy-disabled sync from a failing timer. Prefer an explicit project-aware launcher over globally exporting DISPLAY. A bare display number omits OwnDesk's bus, X authority, Chrome routing and limits.

**Acceptance test.** A clean VM reaches its first verified action without reimaging. A second run makes no changes. A failed registration leaves a visible recovery path. A seeded synthetic cookie survives restart and never appears in a disposable session.

### 5. Test resource and recovery ideas before adopting defaults

**XPS host and lab, medium.** Add a report-only network check that distinguishes offline Wi-Fi, missing routes, DNS failure, expired authentication, intentional disconnect and an unavailable T3 service. Use NetworkManager on this host. Keep service restarts under the existing operator policy.

Compare the existing pool against bounded swap and pressure-aware admission. Start by logging when a new launch would have waited. Retain the slot queue and protect active work. Bounding swap too tightly can trade slow input for killed applications. Test Openbox with the same geometry and apps separately. Upstream can request a GPU render node, while this XPS's TigerVNC 1.13.1 help did not advertise that option and [OwnDesk Chrome](../lib/chrome-launch) disables GPU acceleration. Verify actual renderer support before a GPU experiment.

**Acceptance test.** A network outage causes a clear diagnosis without a reboot. A resource change must improve high-percentile time to correct input under load without increasing lost actions, out-of-memory kills, failed launches or disruption of other desktops.

## How to decide performance claims

The [historical XPS study](benchmark.md) recorded 27/30 passes for both the single Python tool and the earlier one-action design. Median input fell from 604k to 197k tokens and calls from 27 to 9. Those were internal alternatives. The raw trials are unavailable. The [rc.3 VM comparison](round2.md#desktop-results) measured 97.6 MiB for one fresh idle desktop and 1,602.1 MiB for four fresh Chrome desktops, using whole-pool proportional memory in the original-main comparison. These are different workloads and earlier builds. The [four-returning-desktop timeout](round2.md#unresolved-issue-on-four-returning-desktops) left the final field value unknown.

T3OS's author describes fewer machine errors compared with Macs in the [launch README](https://github.com/pingdotgg/t3os/blob/v0.0.6/README.md). That baseline provides no speed, memory or task-success comparison with OwnDesk. A screen-number limit is also a poor proxy for capacity.

For broader product claims, extend the disposable-machine tests in two directions.

1. **Product experience.** Use one common client such as Codex, the same model and effort, identical tasks and budgets, and each project's normal tools. Adapt the [existing fixtures and outcome graders](../bench/README.md). Include a web form, CSV download, native dialog, Unicode input, interrupted client and a return visit with synthetic login. Report unsupported features separately from failed attempts. Record human interventions.
2. **Runtime cost.** Fix CPU, RAM, swap, storage, resolution, Chrome build, network fixture and app versions. Alternate order. Run 1, 2 and 4 sessions, fresh and returning where supported, at least 20 independent batches per condition. Include the always-on viewer, helper processes and external shell children. Record baseline and incremental memory, CPU, swap, queue time, time to first verified input, p50/p95 completion, screenshot bytes, tokens per success, timeouts and failed starts. Keep every attempted run in the accounting.

For the known timeout, capture the focused window, target field, key event, DOM value, paint acknowledgment and pressure counters on the same clock. Read back before retrying. That separates a lost key from a late repaint or a broken observer. Any wrong-thread action, leaked synthetic login or input during exclusive takeover blocks adoption. Publish failures alongside medians.

**Decision for this machine.** Ship disk visibility and reversible retention first. Then deliver an end-to-end doctor and remote progress reporting. Keep queueing and idle reclamation. Evaluate the current Python interface by task outcomes. A fresh-image installer makes sense only if provisioning additional dedicated machines becomes a recurring job.

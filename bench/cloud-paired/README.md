# Paired desktop replay

The lab compares two desktop components on the same disposable Ubuntu runner. It installs T3 OS v0.0.8 at `d40d76f` and the checked-out OwnDesk runtime with Openbox. The lab uses different local users, private profiles, identical Chrome binaries, two cores, 6 GiB per slice, no swap and loopback networking for the measured processes. One stack runs at a time, in balanced order. No model, external account, human viewer, or OS installer participates.

The plan selects Ubuntu 24.04 (the default) or 26.04 with the `ubuntu` field. Each host records the installed version. Score the two versions separately.

The default stress test sends web input as soon as the page is visible and its target has focus. Chrome can report focus before drawing anything. Set `"wait_for_paint":true` for a separate run that also waits for the page's first contentful paint on both desktops. The clock keeps running during this wait. Both modes require the same trusted input and exact results, with no retries. Keep the two sets of scores separate.

## How to read the comparison

The client starts the registered command on each system. `connect_ms` includes process startup, initialization and tool discovery. It excludes the first desktop action. OwnDesk runs through `agent-desktop mcp`. Earlier campaigns through `44946b0` invoked `mcp/server.py` directly, skipping the CLI and its session selection.

Fresh jobs use T3 OS's anonymous MCP session. T3 OS 0.0.8 keeps named screens for up to 30 minutes, so a named disconnect no longer means the desktop was destroyed. OwnDesk supplies a unique ID and explicitly stops the desktop. The second half of a return visit reuses the enrollment ID after full shutdown. Both remembered identity and re-entry are valid, and the site records which occurred. Keep the enrollment time and any fallback visible. Historical runs at 0.0.6 used named sessions and polled the space list with its CLI.

Run `python3 -B bench/cloud-paired/score.py ARCHIVE --require 0.8` to check a campaign. Include the measured commit's `plan.json` alongside every `paired-SEED` directory. The command prints JSON lines, exits nonzero for an incomplete campaign and lists missed task/width combinations on stderr. It reports the six-task mix for continuity, and tests the individual workloads at widths 1, 2 and 4. A fast pooled result cannot offset a slow task.

- `elapsed` is the median of per-VM median OwnDesk / T3 OS completion ratios on identical successful jobs. Each VM has equal weight. A ratio of 0.8 means 20% less elapsed time, 0.5 means twice the speed.
- `through_stop`, `cpu` and `pss` use identical fully successful batches. Batch CPU includes teardown. Continuous-use probes measure CPU until the last action. PSS measures the whole user slice at the end of work, or during the first queue wave. Snapshots with exited or unreadable processes are omitted and the number of matched snapshots is printed.
- `correct_per_hour` includes failed attempts and teardown. The all-attempt p95 is null if too many jobs failed. The required ratio applies to paired time, batch time through stop, CPU and errors. Zero errors on both sides is a tie. The check also requires successful cleanup, lower measured PSS and a smaller installed component on every host. Older archives without component sizes fail that check.
- The desktop sizes are 1280×800 for OwnDesk and 1440×900 for T3 OS. Report this difference, the asymmetric Playwright probe, and any failed grades alongside comparisons. A successful run describes these scripts and machines only.

The host's `component` records sum apparent bytes in the active OwnDesk release or the installed T3 OS desktop scripts, services and assets. This excludes Chrome, system packages and generated browser profiles. It does not measure whole OS image size.

### Desktop input across toolkits

Plans with `fields` also start real GTK and Tk entries on fresh anonymous desktops, at widths 1, 2 and 4. Each trial has a new window class and a varying field position. The wrong field starts focused. The client locates the target in a delivered PNG, clicks it once and submits a short identifier, a sentence and multilingual text. The receiving process records the focus and click events, both fields and every submission. Its background color depends on the entire record. Success requires the exact record on disk and a matching new color in the returned PNG after **each** submission.

Read these rows separately from `mix`. The additional gates cover the private screen reply, first visible target, click through the first visible receipt, sentence and Unicode. The last two include Return and receipt delivery. The clock includes screenshot decoding and any extra frames needed to see an update. Each arm uses its shipping resolution. This tests the desktop interaction loop. It cannot measure how accurately a model reads the screen or solves an open-ended task.

The admission probe verifies three editors under a two-slot OwnDesk limit. T3 OS admits the third desktop immediately, so this test gates correctness and cleanup without comparing its wait to an unconstrained start. Each workload needs intact paired memory observations on at least half of the hosts.

Plans with `live` run continuous workflows after fresh jobs. Live timing excludes teardown because keyed T3 OS screens are retained. The VM retires the disposable account after the test. Failures are counted per whole workflow.

- `orders` completes five orders in one browser profile and reports repeat order time separately.
- `edits` replaces and saves a Mousepad note six times, including an email address, a price and XML. Each save must match the expected bytes on disk. A single final newline is allowed. Repeat times exclude the first edit.
- Plans with `gestures` also run `drag`. The client finds a scrollable list in a screenshot, scrolls three wheel steps, then locates and drags the revealed item to a changing target. The page checks trusted input, focus and exactly one drop of the right item. Total time, scroll to the bottom and drag through acknowledgement are scored separately.
- `clicks` finds six changing targets from MCP screenshots, clicks them through the desktop, and reconnects by thread ID after the third click. It verifies the same X window, a single page load, and six trusted, focused clicks in order. Its gate covers total time, finding a target, clicking through acknowledgement, and reconnect.

Use seeds 29101–29104 for the initial 0.0.8 comparison. Reserve 41001–41012 for confirmation after tuning. Use other seeds for development. Keep a failed confirmation if a change leads to another round.

## Recheck an archive

The [0.0.8 archive](https://github.com/imraghavojha/owndesk/tree/evidence/t3os-v0.0.8) keeps the raw records and the missed targets for each campaign. From the repository root, use the same scorer for both arms. The last command exits nonzero when the run missed a target.

```sh
git fetch origin evidence/t3os-v0.0.8
archive=$(mktemp -d)
git archive FETCH_HEAD | tar -x -C "$archive"
(cd "$archive" && sha256sum --quiet -c SHA256SUMS)
python3 -B bench/cloud-paired/score.py "$archive/52477084578" --require 0.8
```

The [0.0.6 snapshot](https://github.com/imraghavojha/owndesk/tree/056cba09c071fac1c6bffd28b8dd4282cb04ab10/bench/cloud-paired) holds the ten earlier campaigns and their exact replay scripts. This checkout retains [one complete two-host run](evidence/51914826648) for the offline tests.

Each folder contains the plan at the measured Git commit and the original JSON lines, optionally gzip-compressed. The reader checks both release identities, seed completeness, arm balance, resource limits, all 30 batches and 84 submissions per arm per seed. It regenerates expected text, receipt and CSV digests, checks submission sequences and verifies trial counts against batch grades. It cannot recover a screenshot or infer what a real user would have seen.

- `mix` includes native save, Chrome order and CSV, browser-to-editor transfer, Unicode with a decoy window, recovery after killing the test editor and a synthetic return visit. Each has widths 1, 2 and 4. A missing enrollment fails the corresponding visit. Enrollment time is reported separately.
- `queue` is a client-side backlog of three waves at each width. Each job gets a fresh thread and its slot is reused only after stop. The separate `admission` record checks that a third arrival waits on OwnDesk at a cap of two and that an existing editor survives.
- `idle`, `return` and `tools` are separate probes. The last uses Playwright on OwnDesk and keyboard input on T3OS. It compares two ways of performing the task. It does not measure the same API.
- `rate` divides correct jobs by the sum of batch wall times and scales to one hour. `inclusive` adds the measured stop phase. Queue timing already includes stop. Failed attempts consume elapsed time in both. Neither rate includes provisioning, deliberate idle or model time.
- `screen`, `first`, `finish` and `stop` are nearest-rank medians in milliseconds. The first two include attempts reaching the respective milestone. Finish uses correct jobs. Stop measures the batch. The all-attempt p95 treats failures as never completed. CPU is seconds per correct job, excluding the separate stop phase. `faster` counts OwnDesk wins on shared successes.
- `delta_ms` is the median paired finish difference for jobs that both passed. Positive means OwnDesk took longer. `mean_gap_ms` splits the mean paired difference into admission, private screen including MCP, app readiness, first verified input, and the rest of the task. Admission includes queue delay. An editor launch counts toward app readiness. Recovery includes the second editor launch in the last interval.
- `clean_rates` uses only the same batches where every job passed on both stacks. This excludes failed batches and the time they consumed. Use the overall rates to assess delivered work.
- A job fails for an error on **either** stack or an extra acceptance check. See the per-arm records and the workflow log. A failed acceptance check may have no row in `probes.jsonl`. The later campaigns run the extra checks after the timed OwnDesk trials.

The [manager report](../../docs/desktop-manager.md) explains what these measurements cover. The scorer checks launcher placement, worker separation, timeout recovery, saved file and download digests, and successful cleanup.

## Reproduce on disposable hosts

The branch workflow listens for changes to `plan.json`. Use an even number of unique integer seeds. Keep `native_keys` true for the lightweight keyboard helpers or false for PyAutoGUI. Both use the same user actions and independent graders. For a historical run check out the harness SHA from its host record to get the exact adapter and plan. The harness requires a fresh GitHub-hosted Ubuntu image with Chrome and systemd. The script provisions system files, users and cgroup settings. Never run `vm.sh` on an existing host.

## Local acceptance checks

On an empty installed pool the following commands exercise fresh synthetic profiles under a user scope. Each profile is isolated from saved credentials. These checks require a linked installation, system Python with Tk, Chrome and Openbox for the lightweight path. The PID-less Tk check uses libXRes.

```sh
systemd-run --user --quiet --scope -- python3 -IB bench/cloud-paired/host_replay.py --native-keys --wait-window --rounds 1
systemd-run --user --quiet --scope -- python3 -IB bench/cloud-paired/host_replay.py --native-keys --profiles --rounds 1
systemd-run --user --quiet --scope -- python3 -IB bench/cloud-paired/host_replay.py --native-keys --temporary --rounds 1
systemd-run --user --quiet --scope -- python3 -IB bench/cloud-paired/host_replay.py --native-keys --compare-profiles --seed 91 --rounds 6
systemd-run --user --quiet --scope -- python3 -IB bench/cloud-paired/click_replay.py
systemd-run --user --quiet --scope -- python3 -IB bench/cloud-paired/click_replay.py --orders
systemd-run --user --quiet --scope -- python3 -IB bench/cloud-paired/click_replay.py --parallel-orders 18504
```

After at least one Openbox launch, with the pool empty and the helpers still running, check the launcher's placement, worker separation, timeout and recovery on a fresh synthetic desktop.

```sh
systemd-run --user --quiet --scope -- python3 -IB bench/cloud-paired/manager_probe.py
```

The click check alternates real pointer clicks with Playwright locators and switches away from the target tab halfway through each block. The orders check keeps the same client and desktop within a block. Only the first order includes startup. The parallel check uses four fresh clients and requires four free slots. All checks use synthetic pages without saved credentials.

The profile comparison alternates two fresh desktop identities with the same form and CSV per seed. One uses a blank, disk-backed Chrome profile and one uses a blank runtime profile. It records host I/O pressure before each trial, keeps failed attempts and exits nonzero on a miss. Both use the same download location policy. A runtime profile also changes Chrome cache options and initialization, so the pair measures the complete modes.

The local editor is Tk. The VM editor is Mousepad. Compare results within a campaign. Timings on the XPS include unrelated host activity and variable SSD pressure.

# Paired desktop replay

The lab compares two desktop components on the same disposable Ubuntu 24.04 runner. It installs T3OS v0.0.6 at `808d723` and the checked-out OwnDesk runtime with Openbox. The lab uses different local users, private profiles, identical Chrome binaries, two cores, 6 GiB per slice, no swap and loopback networking for the measured processes. One stack runs at a time, in balanced order. No model, external account, human viewer, or OS installer participates.

## Recheck an archive

From the repository root, run the following with Python 3.12.

```sh
python3 -B bench/cloud-paired/compare.py bench/cloud-paired/evidence/51922082175
python3 -B bench/cloud-paired/manager_report.py
python3 -B bench/cloud-paired/xps_report.py
```

Each folder contains the plan at the measured Git commit and the original compressed JSON lines. The reader checks both release identities, seed completeness, arm balance, resource limits, all 30 batches and 84 submissions per arm per seed. It regenerates expected text, receipt and CSV digests, checks submission sequences and verifies trial counts against batch grades. It cannot recover a screenshot or infer what a real user would have seen.

- `mix` includes native save, Chrome order and CSV, browser-to-editor transfer, Unicode with a decoy window, recovery after killing the test editor and a synthetic return visit. Each has widths 1, 2 and 4. A missing enrollment fails the corresponding visit. Enrollment time is reported separately.
- `queue` is a client-side backlog of three waves at each width. Each job gets a fresh thread and its slot is reused only after stop. The separate `admission` record checks that a third arrival waits on OwnDesk at a cap of two and that an existing editor survives.
- `idle`, `return` and `tools` are separate probes. The last uses Playwright on OwnDesk and keyboard input on T3OS. It compares two ways of performing the task. It does not measure the same API.
- `rate` divides correct jobs by the sum of batch wall times and scales to one hour. `inclusive` adds the measured stop phase. Queue timing already includes stop. Failed attempts consume elapsed time in both. Neither rate includes provisioning, deliberate idle or model time.
- `screen`, `first`, `finish` and `stop` are nearest-rank medians in milliseconds. The first two include attempts reaching the respective milestone. Finish uses correct jobs. Stop measures the batch. The all-attempt p95 treats failures as never completed. CPU is seconds per correct job, excluding the separate stop phase. `faster` counts OwnDesk wins on shared successes.
- `delta_ms` is the median paired finish difference for jobs that both passed. Positive means OwnDesk took longer. `mean_gap_ms` splits the mean paired difference into admission, private screen including MCP, app readiness, first verified input, and the rest of the task. Admission includes queue delay. An editor launch counts toward app readiness. Recovery includes the second editor launch in the last interval.
- `clean_rates` uses only the same batches where every job passed on both stacks. This excludes failed batches and the time they consumed. Use the overall rates to assess delivered work. The XPS checker also verifies the presence and order of extra VM checks and the recorded hashes for saved files and downloads.
- A job fails for an error on **either** stack or an extra acceptance check. See the per-arm records and the workflow log. A failed acceptance check may have no row in `probes.jsonl`. The later campaigns run the extra checks after the timed OwnDesk trials.

The [manager report](../../docs/desktop-manager.md) includes each rollout stage. The checker verifies the recorded cgroup placement, the extra acceptance probes and local evidence. It also gives the median gap after dropping each whole VM in turn. These ranges measure sensitivity to the sample and have no confidence level. The timing tables use the original submissions even if a later replay passed.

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

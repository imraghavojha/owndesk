# Paired unattended desktop benchmark

[Results and decision](REPORT.md) · [Numerical appendix](results/DETAILS.md) · [Secondary evidence](SUPPLEMENT.md) · [Workloads and scoring](PROTOCOL.md)

The executable clients drive the two installed products through their public stdio MCP transports. The grader observes actual files, form transactions, clipboard content, trusted page events and window focus. It never sends input to complete a task. These are deterministic replays with a known strategy and a 90 s budget per admitted job. They assign no credit for a viewer, human intervention, opening an app or recognizing a cookie.

The cloud workspace ran Debian 13 with `tail` as PID 1, no systemd user slice and no KVM device. It could run the isolated Xvfb component checks. The real systemd, cgroup and desktop comparisons therefore used disposable GitHub Actions VMs. [Preflight](raw/51902784732) records the initial runner environment. Every primary run independently checks the required resources.

## Verify the committed observations

Use a full Git clone, Git and Python 3.12. The verifier reads each campaign's historical plan from Git. It needs no GitHub credentials, running desktops or external services. Pillow is optional for re-reading the cropped synthetic widgets.

```bash
git clone --branch cloud/owndesk-t3os-paired https://github.com/imraghavojha/owndesk.git
cd owndesk/bench/cloud-paired
python3 -B -m unittest -v
python3 -B verify.py
python3 -B tables.py --check
# Optional, with Pillow installed
python3 -B verify.py --check-png
```

`verify.py` checks the pin and patch identities, host headers, release order, budgets, trial coverage, cleanup records, job failures and uncompressed file hashes. It reconstructs expected documents, CSV bytes and encoded POSTs from the seed. It compares regenerated CSVs with the checked-in files. For a deliberate rebuild, run `python3 -B verify.py --regenerate` then `python3 -B tables.py`. Use `python3 -B tables.py --overview` to print the primary results table. The same seed on another VM can have different timing and outcomes.

## Campaigns

Use the listed harness commit for exact replay. The runtime scripts in this directory also include later grader and diagnostic fixes. The product under test is selected by the plan, independently of the harness revision. The last round uses the corrected CSV count order from [2b613bc](https://github.com/imraghavojha/owndesk/commit/2b613bc4133b08ee4001c9904751314ed5e448cf) for all arms. No prior run was rescored. [Matched focus outcomes](results/focus-pairs.csv) retain each original error next to its new result and link the same ticket across rounds. Each Actions job runs **one** seed on a new VM. No runner gets reused between seeds.

| Evidence | Harness | Seeds | Actions and raw files |
| --- | --- | --- | --- |
| VM preflight | `7f86080` | 17001 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51902784732) · [Raw](raw/51902784732) |
| Initial smoke failure | `a7d32fa` | 17002 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51903245389) · [Raw](raw/51903245389) |
| Pilot | `c4a42fb` | 17003 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51903623004) · [Raw](raw/51903623004) |
| Initial restart check | `2f75ae6` | 17101–17102 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51903835789) · [Raw](raw/51903835789) |
| **Pinned comparison** | `f23a726` | 17201–17208 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51904649021) · [Raw](raw/51904649021) |
| Historical suite and faults | `3abed05` | 17301–17303 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51904957489) · [Raw](raw/51904957489) |
| **Both pins and pause change** | `092e0dc` | 17201–17212 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51905742806) · [Raw](raw/51905742806) |
| Loopback SSH placement | `a2e9878` | 17601–17602 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51905988085) · [Raw](raw/51905988085) |
| Visual stock review | `7346d40` | 17401–17406 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51906311372) · [Raw](raw/51906311372) |
| Matched four-browser restarts | `184cb1a` | 17501–17506 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51906434526) · [Raw](raw/51906434526) |
| **Both pins and first Openbox plus pause** | `c570aae` | 17201–17206 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51906806551) · [Raw](raw/51906806551) |
| **Both pins and final Openbox switcher** | `38160b0` | 17201–17206 | [Run](https://github.com/imraghavojha/owndesk/actions/runs/51908779387) · [Raw](raw/51908779387) |

`own` is [OwnDesk 78da6b0](https://github.com/imraghavojha/owndesk/tree/78da6b070d661f483a5c88e9487ad74b8fea357c). `t3` is [official T3OS v0.0.6](https://github.com/pingdotgg/t3os/tree/808d72338a3f6459b57f8f6be5b9ac6f38ce233f). `opt` is [67b666c](https://github.com/imraghavojha/owndesk/commit/67b666c8de2ba92184d0ef43bc3c90fb1390f3c9) with XFCE. `box` is [9d218e0](https://github.com/imraghavojha/owndesk/commit/9d218e0f0bc37d7bd7f9b2271c116b308f834033) with the same worker and opt-in Openbox in the first Openbox round. In the last comparison `box` selects [aa977b4](https://github.com/imraghavojha/owndesk/commit/aa977b449ae7e1b24a9d75cc0617f19539c967a8), adding a noninteractive window switcher. `rc3` is the original timeout revision [e34dc63](https://github.com/imraghavojha/owndesk/tree/e34dc636a937afc60cfca2ed12c47369eeb73c3c).

## Execute on fresh VMs

The [workflow](../../.github/workflows/cloud-paired.yml) is a branch-only wrapper around [vm.sh](vm.sh). It checks out full history without persisting credentials, runs up to four seeds at a time and uploads reports even when a task fails. It triggers on a push changing this branch's `plan.json`. For reproduction without any push, provision an independent disposable Ubuntu 24.04 x86-64 VM for each seed, using the same image and Chrome build. Do not point it at an existing desktop host. The script installs packages, copies T3OS files into unused paths and creates isolated test users. Destroy each test VM after copying its reports.

The runs used GitHub-hosted `ubuntu-24.04`, image `20261129.29.1`, systemd as PID 1 with cgroup v2, two distinct CPU cores or more, enough RAM for a 6 GiB test account, software rendering, Git, jq, passwordless sudo for provisioning, Google Chrome stable 158.0.8127.88-1 and network access for packages and public source. SSH placement additionally needs OpenSSH server binaries. Match `versions` in that seed's host JSONL. The hosted image, kernel and apt repositories can move. Compare the binary hash before treating another run as build-matched.

Run the following as an ordinary VM operator in an unconfigured account. This example runs the first seed of the final switcher comparison. Change the two assignments for each row and seed above. Do not supply personal accounts, browser profiles, provider keys or desktop client credentials.

```bash
set -eu
harness=38160b0
seed=17201
git clone --branch cloud/owndesk-t3os-paired https://github.com/imraghavojha/owndesk.git
cd owndesk
git checkout --detach "$harness"
echo '4d7a44aee38b1a1aa1f8d52b13b76208c6230098dc9a29b47a65d3f3a9c42998  /opt/google/chrome/chrome' | sha256sum -c -
jq -e --argjson s "$seed" '.seeds | index($s) != null' bench/cloud-paired/plan.json
if test -f bench/cloud-paired/schedule.py; then python3 -B bench/cloud-paired/schedule.py "$seed"; fi
status=0
PAIRED_DISPOSABLE_VM=yes bench/cloud-paired/vm.sh "$seed" || status=$?
mkdir -p reports
printf '%s\n' "$status" > reports/exit.txt
tar -czf "$HOME/$seed.tar.gz" -C reports .
exit "$status"
```

Preserve every archive, including nonzero exits. A task failure makes a job red. A missing or truncated arm invalidates a paired estimate. Keep the original attempt and diagnose why. Do not substitute a replacement. To analyze a manually executed primary campaign, put the archives from that one harness in a dedicated folder. From this branch's latest `bench/cloud-paired` directory run the following with a new output directory.

```bash
set -eu
src=$(mktemp -d)
for archive in /path/to/one-campaign/*.tar.gz; do
    seed=$(basename "$archive" .tar.gz)
    mkdir "$src/$seed"
    tar -xzf "$archive" -C "$src/$seed"
done
python3 -B manual.py "$src" /path/to/new-output
```

For an existing Actions run with unexpired artifacts, `python3 -B collect.py --dest /tmp/paired-raw RUN_ID` uses the GitHub CLI outside the test users. It verifies each ZIP against GitHub's SHA-256 before storing exact JSONL bytes in gzip. Use `--source /path/to/cache` with `RUN_ID/paired-SEED.zip` for pre-downloaded ZIPs. The repository retains the gzip files and both ZIP and payload digests beyond Actions retention. Verify a payload directly with `gzip -dc raw/51904649021/17201-own.jsonl.gz | sha256sum` and compare to its manifest.

## What the VM runs

* Each account gets the same two CPU IDs, 200% quota, 6 GiB memory limit and zero swap allowance. Runtime IP filters restrict benchmark accounts to loopback. The products' own lower limits apply. OwnDesk keeps its 5 GiB desktop pool and 2816 MiB per desktop. T3OS has a 6 GiB limit per private space. Provisioning, rendering and teardown use no real user profile.
* OwnDesk uses the pinned installer, Rust supervisor and Python worker. The benchmark checks installed files against the source. Only `labbox` gets `~/.config/systemd/user/agent-desktop@.service.d/10-paired.conf` with `[Service]` and `Environment=OWNDESK_SESSION=openbox` before the installer reloads its user manager. All product commits leave XFCE as the default. Neither control gets that file. The last harness reads each generated Openbox XML after the timed non-queue batches. `9d218e0` has precisely the supplied two-file diff against `67b666c` outside the benchmark. The last supplied diff named a different input blob (`21733ee`). All three hunks applied unchanged to this branch’s `6642c25`, yielding `861a8fb` with patch ID `d8bf34acebb1627a533d0fa1c960a5305ffce291`. The other intervening commits only affect the benchmark.
* T3OS uses the pinned user units, main display, spaces daemon, private Xvnc/Openbox/tint2 sessions, browser wrapper and `desktop_mcp.py`. The lab copies the desktop subset and replays its Openbox configuration transformation. It uses a per-user ImageMagick 6 command alias for main-screen wallpaper on Ubuntu 24.04. This does not test the full T3OS 26.04 image, viewer or tailnet. OwnDesk uses 1280×800 and T3OS uses 1440×900, each product's native private size.
* [observe.py](observe.py) starts the timed client in `systemd-run --user --scope`. Use that placement over SSH as well. [client.py](client.py) negotiates MCP 2025-06-18, discovers tools and binds each job to a distinct desktop. [tasks.py](tasks.py) uses OwnDesk's `python` and T3OS's native desktop tools. OwnDesk batches PyAutoGUI calls through Python, using the paste helper for non-ASCII text. T3OS uses keyboard chords and its text insertion tool. The strategies share the same readiness checks and per-job budget. Read-only probes and the loopback grader never perform the work. A targeted editor termination is part of the recovery task.
* The schedule is reproducible from [schedule.py](schedule.py). The archived plan supplies the seed order. The scheduler balances arm permutations and shuffles cells. The client uses identical generated product codes, quantities and expected files in each arm. Each account starts fresh. Deliberate visit and diagnostic restarts reuse only the isolated state from their own preceding steps.

For precise definitions and limits see the [protocol](PROTOCOL.md). In `summary.csv`, names ending in `_all` rank unachieved observations last. Blank cells mean the percentile was not reached or the measurement was inapplicable. The companion `_n` counts reached observations. The `clock-flags.csv` file is present when separately sampled timestamps differ by at least 2 ms. In old samples the observer could label several Chrome child types as `chrome.main`. The tables sum all `chrome.*` counts and PSS. The earlier pilot classified some Xvnc processes as `other`, without excluding their memory. Request and response sizes are serialized JSON bytes. They cannot establish token usage.

# Agent environment measurements

Reproduction data for [OwnDesk](https://github.com/imraghavojha/owndesk). The experiments cover fresh operating system installations, shared development hosts and live model tasks. The paired tool replays use the real Codex CLI 0.180.0. A local Responses endpoint supplies fixed calls. The scripted replays use synthetic inputs.

[The matched installation test](boot/duel.md) ran the same Codex tool calls and Git repairs on two hosts in opposite order. OwnDesk took less time on all eight tool-turn medians. T3 OS finished both sparse Git repair workloads faster.

[A disposable kernel](boot/direct.md) added about a second to a single build. [Offline patch checks](checks/README.md#check-a-patch-on-an-offline-worker) avoided two DNS timeouts on workers without a Git identity.

[Starting from unfinished edits](checkout/owner.md) took 46–54% less time with selected files in a new Git repository than with scoped worktrees. The comparison includes the original project’s tests.

[Four parallel repairs on a detached shallow checkout](checkout/assignment.md) took 83% less elapsed time after removing a redundant Git transfer. All 32 runs produced the same Git tree. [Live patch handoffs](live/delivery.md) include 30 model sessions and the upstream failure shared by all four profiles. [Nine further repairs](live/skills.md) tested discovery of the optional skill without a project guide.

[The focused branch](https://github.com/imraghavojha/owndesk/tree/c5ddadfba3073759eef156054071d4c7d3c7c177) ships four shell tools, a KVM worker launcher and an optional [Linux build container](boot/portable.md). [Prepared workers](boot/templates.md#from-a-new-machine-to-a-checked-patch) kept the OS and project separate and reused a sandboxed client installation across 16 verified patches. [Reproduction advice](live/probe.md) changed none of the 64 paired outcomes across 32 public issues. [Named jobs](boot/README.md#named-jobs-on-the-three-tool-profile) check process exit, logs and cleanup across SSH sessions. [CPU quota tests](capacity/README.md#choosing-the-worker-count) explain how it limits concurrency. [Harder repository repairs](live/README.md#harder-python-repairs) include failures and model time. [C++ and TypeScript repairs](live/README.md#live-c-and-typescript-repairs) exposed a slowdown across 48 attempts. These repairs compare earlier shell profiles and guidance.

[Remote command reuse](boot/links.md) cut the median time to repair and return a patch by 39–46% in eight-call tasks. [Collecting four jobs together](boot/waiting.md#collect-several-jobs-at-once) took 32–33% less time than four parallel status calls. [Git candidates](boot/branches.md#faster-candidates-with-compatibility-costs) include faster variants rejected after additional correctness checks.

[Process notifications](boot/waiting.md) cover 240 status observations on real systemd services. [Sparse worktrees](dependencies/scoped.md) measure checked edits with and without returning to a full checkout.

[Installed Codex trials](boot/installed.md) compare the release, the full overlay and a proposed startup change on the same guest. [Four simultaneous builders](dependencies/reuse.md) cover compiler caches with cold, warm and mixed revisions. [Cloud image storage](boot/packages.md) includes update and reinstall checks.

[Live terminal tasks](live/terminal.md) include 32 runs over eight problems. T3 OS solved 16/16 and OwnDesk solved 14/16 on this subset. [Private workspaces](dependencies/overlay.md) compare full and sparse worktrees, disposable overlays and ordinary copies. [Prepared worktrees](dependencies/pool.md) compare repeated edits against temporary overlays and full copies on XFS and ext4. [Tool discovery](boot/resident.md) measures memory with 12 Codex sessions before and after the first tool request.

[Git status during Codex turns](shared/git.md) measures CPU, elapsed time, consistency after deletes and sandbox behavior. [Source navigation](live/navigation.md) compares 64 new cloud repair attempts against 16 failing baselines and passing historical fixes. [Shared VM images](boot/images.md) compare four boots from one installation with and without compression.

[Six fresh installations](boot/size.md) measure the tradeoff between disk footprint, cold startup and concurrent checkouts. [Parallel numerical checks](capacity/nested.md) compare elapsed time, CPU and exact output under several thread settings.

## Running on T3 OS

The [source map](boot/source.md) explains which settings are inherited from the complete release. [The complete installer test](boot/parity.md) boots the published T3 OS release and runs the focused OwnDesk tools inside the resulting VM. A separate test measures how the T3 OS file-watcher settings affect 12 simultaneous worktrees on Ubuntu Minimal. [Final profile checks](boot/parity.md#shipped-cloud-profile) repeat those watches, logout tests and 2,688 sandboxed calls using the committed configuration.

## Starting a coding VM

[Reusable workers](boot/templates.md) measure OS and project storage, fresh identities and verified edits on both Ubuntu releases. [A preinstalled Codex client](boot/templates.md#put-the-agent-client-in-the-base-image) returned verified patches on 12 fresh guests. [Compressed cloud user data](boot/templates.md#smaller-cloud-user-data) fits in 16 KiB.

[The two-tool profile](boot/README.md#sandboxed-client-on-the-two-tool-profile) passed 2,688 sandboxed tool calls on fresh Ubuntu Minimal guests. Both shell profiles had similar elapsed time on each guest.

[Fresh Ubuntu guests](boot/README.md) verified the coding tools and ran a real C build over SSH. The comparison with the published T3 OS package list uses the same cloud image. It separates the benefits of shipping fewer tools from build speed.

[Image size](boot/README.md#standard-and-minimal-images) compares the same package requests on two Ubuntu image variants. [Client trials](boot/README.md#client-setup-and-isolation) cover sandbox prerequisites, both shell profiles and guest setup failures. [SSH jobs](boot/README.md#jobs-after-logout) check completed work and failure output after a disconnect.

[Tool coverage](boot/coverage.md) measures the cost of adding Python modules, developer commands and the entire T3 OS base package list on Ubuntu Minimal.

[Instruction discovery](boot/README.md#how-the-client-finds-the-tools) checks which guides reach Codex when user and project settings already exist. [Concurrent test runs](dependencies/suites.md) measure time to first and last result, memory and failures across four worktrees.

[Four simultaneous builds](scheduling/memory.md) test the T3 OS recommendation to serialize heavy work under memory pressure. The results include compiler kills, time to first completion and the latency of concurrent Git and ripgrep probes.

## Paired replays

| Run | Harness | Access modes | Verified calls |
| --- | --- | --- | ---: |
| [52542565549](https://github.com/imraghavojha/owndesk/actions/runs/52542565549) | [4f24f25](https://github.com/imraghavojha/owndesk/tree/4f24f251b37347441ce85ea70f715580fe2d35a3/bench/agents) | Sandboxed | 6,048 |
| [52544496256](https://github.com/imraghavojha/owndesk/actions/runs/52544496256) | [c093822](https://github.com/imraghavojha/owndesk/tree/c09382250c2e310e7eb2d3d4a33b4e4c06c38ccb/bench/agents) | Sandboxed and full access | 12,096 |

Each directory has the source and upstream SHAs, CPU and OS information, individual call and session results and a summary. Re-score the raw data with the exact harness version listed for the run. From the evidence checkout, verify file integrity with `sha256sum -c SHA256SUMS`.

```sh
git -C /path/to/owndesk show c093822:bench/agents/score.py | \
  python3 - 52544496256/24.04/raw.jsonl | diff - 52544496256/24.04/summary.jsonl
```

The T3 OS arm uses v0.0.8's Bash hook and Codex shell settings. A second arm uses stock Codex. The workspace arm uses the optional OwnDesk tools. Each combination has six rounds with the same inputs in all orders. Each client runs 12 checks in its own directory. `speedup` is the median paired ratio of elapsed times from first launch to last exit, relative to the T3 OS arm. A value of 1.25 means 20% less time. CPU time includes the whole cgroup. Six samples provide a poor estimate of tail latency. The reported cohort p95 is the sample maximum.

On the two-mode run the full-access coding ratio was 1.16–1.18 on the 24.04 worker and 1.34–1.43 on the 26.04 worker. The former missed the 20% target. Different runner hardware and software prevent attributing the difference to the OS release alone. This measures tool execution and client overhead. [Live trials](live/README.md) include inference, approvals and the model's choice of actions.

## Real test execution

The [concurrent test experiment](checks/README.md) compares four built-in shell calls with a Bash batch and two worker limits on Flask, pytest and Django. It includes time, CPU, peak memory, context bytes and all 300 test-suite outcomes.

## Repository scans

[Code searches](checkout/search.md) include 2,880 measured ripgrep processes and an independent cloud check. Combining related patterns in one scan helped on every tested tree. Changing the default thread count did not.

[Run 52550270741](https://github.com/imraghavojha/owndesk/actions/runs/52550270741) used [20221ae](https://github.com/imraghavojha/owndesk/tree/20221aec4964174dfc2f5d0d685b64739f951859/bench/agents) and Git 2.56.1 on two hosted workers. All 4,860 outputs agreed. The first record of each file pins the project commit. The last record must confirm 810 verified outputs.

Each cell below sums 270 calls and, where applicable, the time until the monitor reported ready. The CPU column includes daemon work. A status operation that can refresh the index always precedes diff statistics and a status read with optional locks disabled. Timing starts after cloning and configuration.

| Worker | Checkout | Stock wall, s | Monitor wall, s | Monitor and untracked cache wall, s | CPU for the same three settings, s |
| --- | --- | ---: | ---: | ---: | --- |
| 24.04 | [django](52550270741/24.04/django.jsonl) | 5.107 | 4.449 | 1.535 | 7.340 / 4.554 / 1.646 |
| 24.04 | [owndesk](52550270741/24.04/owndesk.jsonl) | 0.976 | 0.464 | 0.422 | 0.934 / 0.449 / 0.395 |
| 24.04 | [t3code](52550270741/24.04/t3code.jsonl) | 18.465 | 13.179 | 6.253 | 30.194 / 13.414 / 6.416 |
| 26.04 | [django](52550270741/26.04/django.jsonl) | 8.686 | 7.511 | 2.313 | 11.775 / 7.253 / 2.064 |
| 26.04 | [owndesk](52550270741/26.04/owndesk.jsonl) | 1.118 | 0.866 | 0.544 | 1.057 / 0.659 / 0.538 |
| 26.04 | [t3code](52550270741/26.04/t3code.jsonl) | 26.338 | 20.138 | 8.090 | 45.759 / 20.244 / 7.526 |

The T3 Code checkout took 6,074 inotify watches per monitor. The combined setting used 3.5–3.6 MiB proportional memory per monitor as measured with both monitors running. Concurrency multiplies the number of watches. The data compares Git settings on each runner. It does not measure the speed of T3 Code or T3 OS. These settings remain opt-in. A separate local experiment with the untracked-file cache alone produced stale status after a directory became empty. That configuration is excluded from the three tested settings.

## Pre-build resources

[Pre-build resource checks](capacity/README.md) include 148 paired comparisons and an integration test with sibling jobs under a shared CPU and memory budget. The raw files record elapsed time, CPU, output size and whether each limit was visible.

## T3 Code end-to-end server benchmark

We ran the upstream [server reporter](https://github.com/pingdotgg/t3code/blob/5a750d1a8cbf7911424c0d3515eadaba4a784d44/docs/internals/16_performance-regressions.md) on Ubuntu 24.04 with four logical CPUs. This exercises an unmodified T3 Code server and a real Claude CLI with a local mock provider. It measures server overhead with agent scopes disabled. It does not exercise the complete T3 OS image, answer quality or real model latency.

The [workflow](https://github.com/imraghavojha/owndesk/blob/44d3c54bb0dd5c8ddded02116054dacda6dce52c/.github/workflows/ci.yml) pins the upstream revision and CLI. Each experiment used its own worker. Compare settings only within the same run. Times are milliseconds. Throughput is turns per minute. The two runs of each setting are shown individually in execution order.

| Run | Setting | Ready | First request in place | First request in worktree | Pipeline per turn | 5 threads | 20 threads | Median turn at 20 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Control](https://github.com/imraghavojha/owndesk/actions/runs/52555738154) | [server](52555738154/24.04/server.json) | 3688 | 1279 | 1839 | 1326 | 125.5 | 236.3 | 5391 |
| [Cache](https://github.com/imraghavojha/owndesk/actions/runs/52556790621) | [base1](52556790621/24.04/base1.json) | 3946 | 1341 | 1833 | 1350 | 125.3 | 221.3 | 5748 |
| [Cache](https://github.com/imraghavojha/owndesk/actions/runs/52556790621) | [trial1](52556790621/24.04/trial1.json) | 3776 | 1219 | 1860 | 1333 | 125.4 | 224.7 | 5539 |
| [Cache](https://github.com/imraghavojha/owndesk/actions/runs/52556790621) | [trial2](52556790621/24.04/trial2.json) | 1958 | 1225 | 1856 | 1334 | 125.3 | 221.6 | 5522 |
| [Cache](https://github.com/imraghavojha/owndesk/actions/runs/52556790621) | [base2](52556790621/24.04/base2.json) | 3880 | 1254 | 1849 | 1356 | 122.4 | 221.8 | 5483 |
| [Git](https://github.com/imraghavojha/owndesk/actions/runs/52556796316) | [base1](52556796316/24.04/base1.json) | 3080 | 1184 | 1849 | 1172 | 134.6 | 242.3 | 4717 |
| [Git](https://github.com/imraghavojha/owndesk/actions/runs/52556796316) | [trial1](52556796316/24.04/trial1.json) | 3064 | 1056 | 1701 | 1218 | 137.5 | 155.2 | 9255 |
| [Git](https://github.com/imraghavojha/owndesk/actions/runs/52556796316) | [trial2](52556796316/24.04/trial2.json) | 3174 | 1130 | 1730 | 1192 | 131.4 | 233.6 | 5009 |
| [Git](https://github.com/imraghavojha/owndesk/actions/runs/52556796316) | [base2](52556796316/24.04/base2.json) | 3072 | 1068 | 1720 | 1158 | 134.7 | 213.9 | 5258 |

- **Cache** set `NODE_COMPILE_CACHE` only during the trials. The first populated a new directory (40,584,285 bytes by `du -sb`), and the second reused it. A warm restart improved once. Steady-state throughput barely changed.
- **Git** supplied an isolated global config with `core.fsmonitor=true` and `core.untrackedCache=true` during the trials. This tests a configuration change, without proving which repositories the reporter monitored. The first trial lost throughput at 20 threads. The second was within the control range. Faster isolated Git scans do not imply faster agent turns.
- **Decision** Leave both settings out of the defaults. These short trials warrant further investigation before changing the host.

[Foreground Codex sessions](scheduling/foreground.md) share CPU quotas with two builders. Both foreground latency and whole-batch duration matter.

[Background builds](scheduling/README.md) include a run with the original time windows and a second test with 800 verified edits and 192 clean builds. Lowering the background weight helped the slower turns and made median latency worse.

## Concurrent Codex threads

[Shared server results](shared/README.md) separate time to initialize the client, open concurrent threads and complete three turns. The tables include memory use, CPU cost and cold-start misses.

[Grouped operations](shared/README.md#groups-of-related-operations) let both environments use the same number of tool requests. Changing the number of round trips had a larger effect than the difference between the two shell configurations.

## Worktree creation

[Checkout worker settings](checkout/README.md) changed which strategy finished first at one and four simultaneous launches. The test verified the file contents and independent staging areas of 756 worktrees.

## Repeated installs

[Dependency reuse](dependencies/README.md) measures disk, CPU, installation and upstream TypeScript tests on fresh T3 Code and Vue worktrees. It includes the setup costs and two failed parallel Vue test runs.

[Python test environments](dependencies/README.md#python-test-environments) cover 93,600 offline checks across three filesystems. [Snapshot measurements](checkout/README.md#worktree-storage-and-snapshots) include the up-front storage cost and cleanup time.

[Native builds](dependencies/build.md) cover 72 C and C++ builds in new paths. They include cold setup, changed revisions, cache size and binary differences. A [second storage worker](checkout/README.md#checkout-workers-on-three-filesystems) measured automatic and stock checkouts on three volumes.

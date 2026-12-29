# Parallel checkout

The `checkouts` job in [the manual workflow](../.github/workflows/ci.yml) exercises three pinned open source trees. Each repository is cloned to a private, temporary bare repository. The test adds one, two or four detached worktrees at the same time with default Git, `-c checkout.workers=2` or `-c checkout.workers=0`. The latter asks Git to pick a worker count. No user or repository settings are changed.

```sh
python3 -B checkout/checkout.py /path/to/repo > run.jsonl
```

Choose a trusted local source with no submodules or external filters. Allow space on the temporary volume for the object database and four full checkouts. The driver uses a fresh directory for each run. Setup and cleanup are outside the timed section. Wall and CPU time include worktree creation and the first status in each tree. There are six rounds covering every permutation. The page cache stays warm between trials.

The verifier compares Git's index to the source tree, then hashes the actual checked out files with another empty index. Each worktree stages a different value under the same filename. All values must survive until verification. Trial rows are emitted only after these checks and removal of the disposable worktrees. A complete run has one metadata row and 54 trial rows per repository.

## Hosted results

[Run 52561091972](https://github.com/imraghavojha/owndesk/actions/runs/52561091972) completed 324 cohorts and verified 756 worktrees on four-vCPU hosts using Git 2.56.1. Every source tree matched in both verification passes. The upstream [T3 Code Linux default](https://github.com/pingdotgg/t3code/blob/5a750d1a8cbf7911424c0d3515eadaba4a784d44/apps/server/src/vcs/GitVcsDriverCore.ts#L153-L160) is automatic workers when the repository provides no override. The test exercises the underlying Git operation with a detached HEAD. It excludes fetching, branch resolution, other server work and installation.

Median seconds per group, including the first clean status. CPU sums over children. The last column is the median of six matched auto / stock wall ratios. Over 1 favors the stock Git setting.

| Ubuntu | Tree | Worktrees | Stock | Two workers | Auto | CPU stock / two / auto | Auto ÷ stock |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [24.04](../52561091972/24.04/host.txt) | [owndesk](../52561091972/24.04/owndesk.jsonl) | 1 | 0.071 | 0.061 | 0.056 | 0.070 / 0.082 / 0.092 | 0.803× |
| [24.04](../52561091972/24.04/host.txt) | [owndesk](../52561091972/24.04/owndesk.jsonl) | 2 | 0.072 | 0.070 | 0.072 | 0.140 / 0.183 / 0.188 | 0.990× |
| [24.04](../52561091972/24.04/host.txt) | [owndesk](../52561091972/24.04/owndesk.jsonl) | 4 | 0.108 | 0.119 | 0.123 | 0.416 / 0.451 / 0.464 | 1.144× |
| [24.04](../52561091972/24.04/host.txt) | [django](../52561091972/24.04/django.jsonl) | 1 | 0.691 | 0.621 | 0.545 | 0.706 / 0.901 / 0.973 | 0.792× |
| [24.04](../52561091972/24.04/host.txt) | [django](../52561091972/24.04/django.jsonl) | 2 | 0.780 | 0.749 | 0.701 | 1.535 / 2.053 / 1.869 | 0.896× |
| [24.04](../52561091972/24.04/host.txt) | [django](../52561091972/24.04/django.jsonl) | 4 | 1.172 | 1.371 | 1.289 | 3.782 / 4.150 / 3.971 | 1.098× |
| [24.04](../52561091972/24.04/host.txt) | [t3code](../52561091972/24.04/t3code.jsonl) | 1 | 4.322 | 3.431 | 2.902 | 4.380 / 5.190 / 5.828 | 0.658× |
| [24.04](../52561091972/24.04/host.txt) | [t3code](../52561091972/24.04/t3code.jsonl) | 2 | 4.856 | 4.472 | 4.144 | 9.054 / 11.783 / 11.370 | 0.887× |
| [24.04](../52561091972/24.04/host.txt) | [t3code](../52561091972/24.04/t3code.jsonl) | 4 | 7.108 | 8.519 | 8.117 | 22.306 / 24.521 / 23.749 | 1.147× |
| [26.04](../52561091972/26.04/host.txt) | [owndesk](../52561091972/26.04/owndesk.jsonl) | 1 | 0.058 | 0.051 | 0.050 | 0.058 / 0.067 / 0.074 | 0.813× |
| [26.04](../52561091972/26.04/host.txt) | [owndesk](../52561091972/26.04/owndesk.jsonl) | 2 | 0.060 | 0.056 | 0.060 | 0.116 / 0.145 / 0.150 | 0.970× |
| [26.04](../52561091972/26.04/host.txt) | [owndesk](../52561091972/26.04/owndesk.jsonl) | 4 | 0.086 | 0.091 | 0.097 | 0.319 / 0.347 / 0.356 | 1.110× |
| [26.04](../52561091972/26.04/host.txt) | [django](../52561091972/26.04/django.jsonl) | 1 | 0.593 | 0.507 | 0.450 | 0.606 / 0.721 / 0.762 | 0.757× |
| [26.04](../52561091972/26.04/host.txt) | [django](../52561091972/26.04/django.jsonl) | 2 | 0.672 | 0.717 | 0.684 | 1.154 / 1.567 / 1.533 | 1.048× |
| [26.04](../52561091972/26.04/host.txt) | [django](../52561091972/26.04/django.jsonl) | 4 | 1.054 | 1.489 | 1.400 | 2.977 / 3.278 / 3.336 | 1.299× |
| [26.04](../52561091972/26.04/host.txt) | [t3code](../52561091972/26.04/t3code.jsonl) | 1 | 4.082 | 2.939 | 2.978 | 4.056 / 3.869 / 4.924 | 0.769× |
| [26.04](../52561091972/26.04/host.txt) | [t3code](../52561091972/26.04/t3code.jsonl) | 2 | 4.093 | 4.084 | 3.999 | 6.845 / 8.989 / 9.183 | 0.999× |
| [26.04](../52561091972/26.04/host.txt) | [t3code](../52561091972/26.04/t3code.jsonl) | 4 | 6.579 | 7.763 | 7.780 | 17.499 / 19.485 / 18.925 | 1.160× |

With one worktree, automatic workers beat stock Git in all six median paired comparisons. With four simultaneous worktrees, stock Git beat automatic in all six. A single permanent override would slow down one of these cases. Results for a single worktree should not be extrapolated to a burst of parallel launches.

## Worktree storage and snapshots

We created fresh 5 GiB loopback filesystems on one [Ubuntu 26.04 worker](../52566789877/26.04/host.txt). They had the same backing disk and used `noatime`. XFS used reflinks as in [T3 OS](https://github.com/pingdotgg/t3os/blob/v0.0.8/docs/why.md). Each filesystem had its own bare Git repository. The [40 batches](../52566789877/26.04/storage.jsonl) checked 100 separate T3 Code worktrees of 41,725 files each. The [driver](storage.py) checked the expected tree hash both in the normal index and from all files using a fresh index, appended a different value to the same file in each tree and checked its contents and staging area independently.

[Run 52566789877](https://github.com/imraghavojha/owndesk/actions/runs/52566789877) used automatic checkout workers. The XFS copy used `cp -a --reflink=always` and the Btrfs copy used a writable subvolume snapshot. Both started from a pristine materialization of the same commit. Both still needed their own worktree registration, index reset and first status. Single-agent trials and bursts of four share the same machine. Each row is the median of four batches. Ready includes first status. Synced adds a filesystem flush. CPU covers only the ready phase. Disk is the change in free blocks across the whole batch, before modifying any files. Cleanup runs after verification.

| Agents | Filesystem | Method | Ready s | CPU s | Added MiB | Synced s | Cleanup s |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | xfs | Git | 3.32 | 6.64 | 600.5 | 5.67 | 1.91 |
| 1 | xfs | Reflink | 9.64 | 9.08 | 33.5 | 9.70 | 1.86 |
| 1 | btrfs | Git | 3.84 | 6.66 | 584.7 | 5.18 | 1.89 |
| 1 | btrfs | Snapshot | 5.54 | 5.50 | 5.4 | 5.55 | 12.88 |
| 1 | ext4 | Git | 2.86 | 5.77 | 596.1 | 4.70 | 1.25 |
| 4 | xfs | Git | 14.31 | 27.40 | 2402.1 | 16.71 | 8.01 |
| 4 | xfs | Reflink | 16.84 | 49.49 | 134.2 | 16.89 | 8.08 |
| 4 | btrfs | Git | 15.03 | 34.01 | 2343.7 | 17.56 | 9.95 |
| 4 | btrfs | Snapshot | 9.64 | 30.31 | 21.5 | 9.68 | 14.84 |
| 4 | ext4 | Git | 8.51 | 23.56 | 2384.4 | 11.54 | 5.25 |

The reusable seed cost another 600.4 MiB and 2.12 s on XFS, or 585.0 MiB and 3.33 s on Btrfs. With that seed, four snapshots occupied about 606.5 MiB, compared with 2,344 MiB for four regular worktrees on Btrfs. An isolated checkout could cost more disk with the seed. Neither method tracked changes to the original project after the seed was created. An actual implementation would have to manage one or more commit-specific seeds.

Btrfs cleanup explicitly waited for pending subvolume deletion, adding visible latency. Git on ext4 had the lowest median ready time here. The worker used nested filesystems, small volumes, cached Git objects and fresh directories. Results can vary with physical storage, metadata layout, checkout worker count and tree size. These experiments do not justify a new volume layout or a snapshot manager.

## Checkout workers on three filesystems

[Run 52570231617](https://github.com/imraghavojha/owndesk/actions/runs/52570231617) used a [second four-CPU worker](../52570231617/26.04/host.txt), without any seeds or clones. It measured [72 batches](../52570231617/26.04/storage.jsonl) and verified 180 full worktrees. The same file and independent staging checks apply. Values are median seconds from six batches. Stock leaves `checkout.workers` unset in git with no global or system Git config. Auto uses the [Linux fallback in T3 Code](https://github.com/pingdotgg/t3code/blob/5a750d1a8cbf7911424c0d3515eadaba4a784d44/apps/server/src/vcs/GitVcsDriverCore.ts#L153-L160) of zero. These are command-line checkout timings. Server startup, fetching, agent launches and model calls are separate costs.

| Agents | Filesystem | Stock ready | Auto ready | Stock CPU | Auto CPU | Stock synced | Auto synced |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | xfs | 2.915 | 2.388 | 2.959 | 4.090 | 5.505 | 5.554 |
| 1 | btrfs | 3.213 | 2.166 | 3.129 | 3.709 | 5.334 | 4.379 |
| 1 | ext4 | 3.063 | 2.062 | 2.986 | 3.698 | 5.713 | 5.018 |
| 4 | xfs | 8.549 | 10.902 | 13.607 | 15.551 | 12.859 | 13.616 |
| 4 | btrfs | 7.629 | 8.509 | 14.978 | 19.968 | 13.742 | 12.044 |
| 4 | ext4 | 6.099 | 8.690 | 13.633 | 13.222 | 13.274 | 14.057 |

Auto was quicker to first status on all three single checkouts. Stock was quicker on all three bursts of four. This pattern did not always hold after a full filesystem flush. None of these experiments measures a server's speculative checkout or an end-to-end T3 Code thread.

## Creating worktrees at the same time

**Keep parallel checkouts.** In a [complete installer trial](https://github.com/imraghavojha/owndesk/actions/runs/52624905283), Git failed to read a sibling worktree's `commondir` while both were being created. [T3 Code already retries this failure](https://github.com/pingdotgg/t3code/blob/5a750d1a8cbf7911424c0d3515eadaba4a784d44/apps/server/src/vcs/GitVcsDriverCore.ts#L11617-L11624). We adopted one 50 ms retry in the [test driver](checkout.py) for that diagnostic, only when the requested worktree is absent. Other errors still fail the run. No change to Git or to T3 Code is required.

The [registration stress test](registration.py) launched eight detached registrations together with `--no-checkout`, 120 times per host. Each host needed nine retries out of 960 registrations. All 18 retries succeeded. No retries were needed across the separate 144 complete checkouts below.

| Git 2.56.1, four checkouts | Parallel, s | Serial registration, s | Fully serialized, s |
| --- | ---: | ---: | ---: |
| [Ubuntu 24.04](../52629486366/24.04/system.jsonl) | 4.020 | 4.090 | 10.491 |
| [Ubuntu 26.04](../52629486366/26.04/system.jsonl) | 5.583 | 5.551 | 14.435 |

Medians over all six orders. Each checkout contained the same 41,725 tracked files from T3 Code. After timing, the driver checked the clean status, rebuilt the tree hash using an independent index and verified hook arguments. Splitting registration and checkout changed the old revision delivered to `post-checkout` from all zeroes to the current commit. It offered no consistent speedup. Serializing the entire operation took about 2.6 times as long.

Run `registration` in the [workflow](https://github.com/imraghavojha/owndesk/blob/e5a5fce358e965e90474c4a0f074d89819046f36/.github/workflows/ci.yml).

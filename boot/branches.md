# From a checkout to a verified change

## Scope for a known task

The [verification run](https://github.com/imraghavojha/owndesk/actions/runs/52655689583) completed 180 sandboxed edits on [Ubuntu 24.04](../52655689583/24.04/minimal/branches.jsonl) and [Ubuntu 26.04](../52655689583/26.04/minimal/branches.jsonl). Each VM had four vCPUs, 6 GiB of memory and three independent data volumes. A local shallow Git repository already contained [41,725 tracked paths](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44). The task changed the diagnostic for a missing entry point in the preview bundle script. Each worker had a different label. The [driver](https://github.com/imraghavojha/owndesk/blob/914a179172531a673b5f6556eadd3cfeddb6ed17/boot/branches.py) first changed a test and required that exact failure. After editing the implementation, the worker exported two files with `agent-check --files`. The tests ran in a clean checkout inside the Codex workspace-write sandbox.

| Workers | Editing checkout | Test checkout | Until verified, s | Cleanup, s | Remaining disk, MB |
| ---: | --- | --- | ---: | ---: | ---: |
| 1 | Full | Full | 10.476 | 1.180 | 625.1 |
| 1 | Sparse | Full | 4.954 | 0.058 | 7.5 |
| 1 | Sparse | Sparse | 0.730 | 0.046 | 7.5 |
| 4 | Full | Full | 34.871 | 4.907 | 2,500.4 |
| 4 | Sparse | Full | 17.520 | 0.180 | 30.0 |
| 4 | Sparse | Sparse | 1.122 | 0.172 | 30.0 |

Each cell is the median of 12 observations, two orders on ext4, XFS and Btrfs on each guest. The time column ends after all workers have checked their patches against a staged Git diff. Outside the clock, the harness also applied each patch against the base in a separate index and verified its full Git tree. The tree lists were identical across modes for each worker count. Disk is the change in filesystem usage after sync, with temporary review checkouts already gone. It excludes peak temporary space and the initial repository. Cleanup includes removing worker directories and waiting for the filesystem.

For four workers, reducing only the editing checkout cut elapsed time by 45–55% on the three filesystems. The second reduction is specific to tests with a known dependency boundary. These trials ran the same explicit upstream test file in all modes. A sparse checkout can silently skip other test files or mask dependencies. Start with a full checkout if you do not know what a job needs. These measurements exclude model time, OS setup, network fetches and package installation.

This run used Git commands directly for workspace creation and enabled worktree configuration before timing. The [launcher](https://github.com/imraghavojha/owndesk/commit/9841b1fa01b68b6e7d3867819ffc9cbebda1649c) added later coordinates concurrent starts from an unprepared repository. It holds a lock only while registering a worktree and setting sparse configuration. The [matched comparison](duel.md) includes ordinary Git on T3 OS.

## Alternatives with different tradeoffs

An [earlier run](https://github.com/imraghavojha/owndesk/actions/runs/52650588772) exercised 220 sandboxed edits across [24.04](../52650588772/24.04/minimal/branches.jsonl) and [26.04](../52650588772/26.04/minimal/branches.jsonl). It ran the suite directly in the working checkout. The harness staged and checked the patch separately. The extra clean check in the table above changes the workload, so compare methods within each run.

| Four workers | Volume | Until checked, s | Cleanup, s | Remaining disk, MB |
| --- | --- | ---: | ---: | ---: |
| Linked worktrees | ext4 | 11.945 | 2.147 | 2,500 |
| Ordinary copies | ext4 | 37.856 | 6.377 | 3,135 |
| FUSE overlay | ext4 | 6.057 | 0.344 | 23 |
| Sparse local clones | ext4 | 10.134 | 0.177 | 665 |
| Linked worktrees | XFS | 17.738 | 9.008 | 2,515 |
| Reflink copies | XFS | 42.425 | 9.827 | 138 |
| Snapshots | Btrfs | 2.268 | 14.770 | 24 |

Each cell uses four batches. For Btrfs snapshots, cleanup includes an explicit wait for deleted subvolumes to finish reclaiming space. This matters for sustained throughput, even when a user can start the next task first. The local sparse clone borrowed from a shallow repository, which can cause Git to copy objects. It used more space than the sparse linked worktrees. No additional filesystem or desktop service is required for the linked workflow.

## Reproduce

Use the [pinned verification workflow](https://github.com/imraghavojha/owndesk/blob/914a179172531a673b5f6556eadd3cfeddb6ed17/.github/workflows/ci.yml) on disposable runners with `handoff`, or the [earlier version](https://github.com/imraghavojha/owndesk/blob/2bb52b33ecfc43c91701d7cbc152358ea7164cff/.github/workflows/ci.yml) with `branches`. Group rows by `n` and `mode` and take medians of `total_s`, `cleanup_s` and `disk`. The two sparse paths in the first table are `limited` and `targeted`.

## Faster candidates with compatibility costs

[Another 240 repairs](https://github.com/imraghavojha/owndesk/actions/runs/52662503199) used six configurations on [Ubuntu 24.04](../52662503199/24.04/minimal/branches.jsonl) and [26.04](../52662503199/26.04/minimal/branches.jsonl). Each row gives the median of four trials in seconds through patch generation and an independent comparison with Git. The driver also reapplied every patch into a fresh index after timing. All configurations returned the same Git trees for a given assignment.

| Configuration | 24.04 single | 24.04 four | 26.04 single | 26.04 four |
| --- | ---: | ---: | ---: | ---: |
| Plain Git, two known tracked files | 0.849 | 1.377 | 0.762 | 1.179 |
| [OwnDesk](https://github.com/imraghavojha/owndesk/tree/2cfcac53b29bf66a6645532806e56cb98d6ef819) | 1.072 | 1.846 | 0.960 | 1.523 |
| Include agent project settings | 1.101 | 1.852 | 0.961 | 1.541 |
| Also use a sparse Git index | 0.881 | 1.500 | 0.828 | 1.305 |
| Change only verification | 1.026 | 1.753 | 0.900 | 1.422 |
| Sparse index with settings and new verification | 0.860 | 1.417 | 0.757 | 1.202 |

The sparse index cut retained space per worker from about 7.5 MB to 2.3 MB. Checking out `.agents` and `.codex` avoided index expansion during the repair's status checks. A separate local check with Git 2.43.0 and 2.56.1 under the Codex workspace-write sandbox found that `git ls-files` and `git ls-files --stage` still emitted read-only filesystem errors. The same issue appeared with Django, Vue, Flask and fmt checkouts. The shipped worktree keeps a full index.

The [verification experiment](stages.patch) applied a patch to an index, then materialized the result. On a separate regression case a changed test outside the chosen scope stayed absent. A check using test discovery could therefore pass while the original verification failed. A checkout with changed line-ending attributes could also differ from the actual receiver. OwnDesk keeps the check that applies the patch to an existing checkout.

For reproduction use the [pinned workflow](https://github.com/imraghavojha/owndesk/blob/d1138b38f2e4c0df73cdf3a473291856a3041929/.github/workflows/ci.yml) with `stages`. The [harness](stages.sh) uses six vCPUs per VM, 10 GiB of RAM, Codex CLI 0.180.0 and the same 41,725-path T3 Code checkout for every trial. Plain Git uses a diff of existing tracked files. The general helper also handles new files and selected changes from an unstaged, sandboxed working copy.

## How much of the index does verification need?

Two follow-ups used the same scoped repair on Ubuntu Minimal VMs. Rows report median seconds over four trials with one and four workers. Compare each candidate with the shipped helper in the **same** run. Each experiment checked 160 resulting trees across both hosts and all modes, including a plain Git control. All matched.

| Experiment | Selection method | Ubuntu 24.04, one / four | Ubuntu 26.04, one / four |
| --- | --- | ---: | ---: |
| [Copy the checkout index](https://github.com/imraghavojha/owndesk/actions/runs/52669604506) | Shipped | 0.896 / 1.443 | 0.772 / 1.334 |
| | Copy the full index | 0.860 / 1.372 | 0.717 / 1.215 |
| | Copy a sparse index | 2.066 / 2.945 | 1.279 / 2.059 |
| [Separate indexes](https://github.com/imraghavojha/owndesk/actions/runs/52670494792) | Shipped | 0.760 / 1.283 | 0.752 / 1.161 |
| | Select with a sparse index | 1.264 / 2.021 | 1.962 / 2.857 |
| | Also change the checkout step | 1.256 / 1.992 | 1.929 / 2.842 |

[Copying the full index](selection.patch) brought a small saving at the cost of separate handling for deleted files outside the sparse checkout. [Limiting the selection index](extract.patch) made this workload slower even with [a different checkout](receiver.patch). The latter would also skip the post-checkout hook. None shipped. Reproduce the two experiments with the [workflow](https://github.com/imraghavojha/owndesk/blob/4f97a0d8855b5e475e7521f318dca897f7ce9fb9/.github/workflows/ci.yml) using `selection` or `extract`. The raw observations are under the run numbers above, in each release's `minimal/branches.jsonl`.

### A partial index for named files

[Run 52673318651](https://github.com/imraghavojha/owndesk/actions/runs/52673318651) used [this version of the helper](https://github.com/imraghavojha/owndesk/tree/7de06a7c363dd683772002809a399daf26cdb28c) and the same repair protocol. [The candidate](paths.patch) staged only the named paths and compared changed paths, modes and object IDs with those in a clean receiving checkout. The two hosts produced 160 matching trees. The numbers are medians in seconds.

| Method | [Ubuntu 24.04](../52673318651/24.04/minimal/branches.jsonl), one / four | [Ubuntu 26.04](../52673318651/26.04/minimal/branches.jsonl), one / four |
| --- | ---: | ---: |
| Plain Git for existing tracked files | 1.025 / 1.592 | 0.889 / 1.390 |
| Shipped helper | 1.335 / 2.108 | 1.167 / 1.774 |
| Partial with tracked attributes | 1.154 / 1.772 | 1.006 / 1.577 |
| Partial without attributes | 1.094 / 1.700 | 0.941 / 1.472 |

Two local checks changed the decision. When a tracked `.gitattributes` was missing in the source checkout, [dropping the attribute lookup](partial.patch) lost Git's line-ending conversion. Both candidates also missed a required deletion when replacing a file `foo` with `foo/qux` and selecting the new path. The shipped helper returned a working patch for that refactor. Keep the whole-tree comparison. Reproduce with `paths` in the [workflow](https://github.com/imraghavojha/owndesk/blob/4f84ca608978bd8bf817521999d50dfe00200373/.github/workflows/ci.yml).

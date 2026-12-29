# Git work in Codex turns

**Leave Git's defaults in place.** A prepopulated untracked cache lowered CPU use on the 41,725-file [T3 Code tree](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44). The default status display then reported a directory even after its last file was removed. Asking for all untracked files passed that probe but changes output for every caller in the repository. A separate filesystem monitor introduced socket errors inside the sandbox.

## One application server, separate checkouts

[Two hosted workers](https://github.com/imraghavojha/owndesk/actions/runs/52625580105) ran the real Codex 0.180.0 app server with fixed local model replies. Each thread made 18 workspace-write calls. It read documentation and project metadata, edited a tracked file, created and renamed an untracked file, checked status and removed the temporary file, three times. Each of the six permutations of policy order ran once with one thread and once with four.

Every clean clone had a separate index. Time includes policy setup, starting the app server, all turns and closing the process. The common clone and external verification are excluded. Each row reports medians. The ratio is the median of six paired default elapsed times divided by the corresponding candidate times. It can differ from dividing the displayed medians.

| Ubuntu | Threads | Setting | Setup s | Total s | CPU s | Paired ratio | Faster |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| [24.04](../52625580105/24.04/warm.jsonl) | 1 | Default | 0.000 | 3.030 | 6.977 | 1.000 | — |
| [24.04](../52625580105/24.04/warm.jsonl) | 1 | Cache | 0.164 | 2.615 | 5.742 | 1.101 | 4/6 |
| [24.04](../52625580105/24.04/warm.jsonl) | 1 | Cache and all | 0.175 | 2.575 | 5.642 | 1.048 | 6/6 |
| [24.04](../52625580105/24.04/warm.jsonl) | 4 | Default | 0.000 | 8.051 | 28.815 | 1.000 | — |
| [24.04](../52625580105/24.04/warm.jsonl) | 4 | Cache | 1.001 | 7.390 | 24.878 | 1.105 | 5/6 |
| [24.04](../52625580105/24.04/warm.jsonl) | 4 | Cache and all | 1.103 | 7.715 | 24.057 | 1.074 | 4/6 |
| [26.04](../52625580105/26.04/warm.jsonl) | 1 | Default | 0.000 | 2.386 | 5.838 | 1.000 | — |
| [26.04](../52625580105/26.04/warm.jsonl) | 1 | Cache | 0.131 | 2.442 | 5.373 | 0.971 | 2/6 |
| [26.04](../52625580105/26.04/warm.jsonl) | 1 | Cache and all | 0.269 | 2.429 | 5.403 | 1.041 | 4/6 |
| [26.04](../52625580105/26.04/warm.jsonl) | 4 | Default | 0.000 | 8.056 | 28.785 | 1.000 | — |
| [26.04](../52625580105/26.04/warm.jsonl) | 4 | Cache | 0.708 | 6.766 | 23.051 | 1.172 | 6/6 |
| [26.04](../52625580105/26.04/warm.jsonl) | 4 | Cache and all | 0.922 | 6.863 | 22.154 | 1.170 | 6/6 |

**Cache** sets `core.untrackedCache=true` and primes the index with `git status --porcelain`. **Cache and all** also sets `status.showUntrackedFiles=all`. Both added 294,725 bytes to the index in the single-thread diagnostic runs. The four-thread median paired CPU ratios for the second setting were 1.198 and 1.260. Once setup was included, elapsed-time ratios were 1.074 and 1.170.

## Why the checks matter

Each policy also had a separate six-turn traced run per worker. All 18 observed internal Git status invocations in each trace explicitly disabled the filesystem monitor. Both workers ran Git 2.56.1. The [probe](turns.py) created a nested untracked directory with one file, primed Git, removed that file, then compared the client's status command with an uncached read. The cache-only arm reported the stale directory on both workers. Git 2.43.0 showed the same behavior on a separate Linux machine. The other two policies agreed with the uncached read. The stale result was in the separate deletion probe. The 3,348 requested operations and final file contents all passed.

An [earlier comparison](https://github.com/imraghavojha/owndesk/actions/runs/52621527023) warmed with an explicit `--untracked-files=all` and tried enabling both the untracked cache and built-in filesystem monitor. All 180 explicitly requested status checks in the measured monitor arm reported an IPC warning while returning the right files. The three traced calls per host did too. Including daemon setup, the four-thread median paired elapsed-time ratios were [1.051](../52621527023/24.04/turns.jsonl) and [1.005](../52621527023/26.04/turns.jsonl). Keep the sandbox intact.

To repeat, use `warm` and `turns` in the [workflow](https://github.com/imraghavojha/owndesk/blob/4ed9a683da6ded911709bf6f948deb7eaa190bb4/.github/workflows/ci.yml). The results measure Git and tool overhead with scripted turns. Model inference and external services are absent.

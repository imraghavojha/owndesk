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

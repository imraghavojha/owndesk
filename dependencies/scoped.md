# Sparse worktrees and shared dependencies

Two separate four-vCPU Ubuntu 24.04 runners repeated the same [checkout, edit and test](scoped.py). The source was [T3 Code at 5a750d1](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44). Git 2.56.1 used automatic checkout workers for every arm. Each checkout started with the same objects and warm pnpm 12.26.0 content store. The two shared cases also used pnpm's experimental global virtual store.

These results depend on knowing the files required for the task. The repository contains 41,725 tracked files, including a large collection of vendored repositories under `.repos`. The sparse checkout materialized 3,067. Discovery of that scope is outside the clock. The [ordinary worktree and cache measurements](README.md) cover setup and an additional repository.

## Four concurrent edits

Each number is the median of four batches with varied order. Time to edit includes checkout and clean status, offline frozen install with scripts disabled, a staged code and test change, running the five test files, adding the documentation directory and staging a different value per checkout. CPU is child process CPU time over those phases. Space measures new allocated bytes through dependency installation including the store and Git metadata. Restored time also includes materializing the rest of the tree and checking the staged result. Verification, aggregate collection and cleanup outside those phases are excluded.

| Host | Files | Store | To edit s | CPU s | New MiB | Restored s |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Intel | Full | Local | 14.373 | 39.15 | 2453.1 | 14.471 |
| Intel | Sparse | Local | 7.972 | 25.08 | 354.5 | 14.062 |
| Intel | Full | Shared | 12.537 | 36.52 | 2393.3 | 12.634 |
| Intel | Sparse | Shared | 6.506 | 22.45 | 294.7 | 12.650 |
| AMD | Full | Local | 16.700 | 41.91 | 2453.1 | 16.829 |
| AMD | Sparse | Local | 8.450 | 26.35 | 354.5 | 15.224 |
| AMD | Full | Shared | 13.507 | 38.59 | 2393.3 | 13.637 |
| AMD | Sparse | Shared | 6.439 | 22.10 | 294.7 | 13.166 |

Sparse plus shared finished the edit sooner than full plus local in all eight paired batches. The median paired speedups on the two hosts were 2.23× and 2.61×. With full restoration they were 1.15× and 1.30×. For one agent the same speedups fell from 1.59× to 0.91× and from 2.00× to 0.98×. Expanding a few directories was cheap. Paying for every file at the end erased the solo gain.

## Verification

Each host ran four preparation batches plus 32 timed batches. All four preparation cases first reproduced the new zero-duration assertion on the unfixed code. Each fixed workspace passed 198 tests with identical test-name and status digests across all arms. Each staged tree hash matched the full checkout for that agent and stayed unchanged after restoration. All 41,725 tracked paths were present again, the original commit was unchanged, and all four simultaneous edits were distinct. Across 168 workspaces this verified 33,264 passing assertions and eight expected failures. The sample patch is a test fixture.

- [Intel run](https://github.com/imraghavojha/owndesk/actions/runs/52600121224) with [environment](../52600121224/24.04/host.txt) and [records](../52600121224/24.04/install.jsonl).
- [AMD repeat](https://github.com/imraghavojha/owndesk/actions/runs/52603127185) with [environment](../52603127185/24.04/host.txt) and [records](../52603127185/24.04/install.jsonl).

Select `scoped` in [the workflow](https://github.com/imraghavojha/owndesk/blob/765fd09f9a76af25c2a0828cd225f74434eafa69/.github/workflows/ci.yml). For new work, only narrow the checkout when the source directories, tool configuration and test dependencies are known. Missing files disappear from ordinary filesystem searches. Some package managers and tools expect a local store. Use a full worktree for open-ended exploration.

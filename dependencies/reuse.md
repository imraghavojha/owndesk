# Four builders using one compiler cache

When four agents compile similar changes in trusted worktrees, a fresh shared cache can be empty for all four lookups of the same input. Letting one build populate the cache before starting the others helped on all six workers. For existing projects the main requirement is a common [ccache configuration](build.md). A global build queue can waste time.

## Same revision with different changes

[Run 52606763322](https://github.com/imraghavojha/owndesk/actions/runs/52606763322) compared four strategies on each four-CPU hosted runner. Each job ran four rounds, rotating which method went first. Each cell shows median wall seconds for the whole batch, including configuration, compilation and verification. The speedups use paired ratios against plain builds. First result means the earliest verified completion.

* **Plain** starts four builds at once, each with two workers.
* **Cache** adds a shared, initially empty ccache.
* **Prime** gives the first build four workers. All four configure concurrently. The other builds each use two workers and begin compiling as soon as the first finishes compiling.
* **Lock** lets all builds start with two workers each. A small [experimental launcher](reuse.py) holds a lock on a checksum of the input source during each ccache invocation. Ccache still checks headers, flags and other inputs. The lock only decides when to run.

| Project and Ubuntu | Plain | Cache | Prime | Lock | Prime speedup | First result speedup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [zlib 24.04](../52606763322/24.04/zlib/build.jsonl) | 6.11 | 6.51 | 2.33 | 2.88 | 2.64× | 3.13× |
| [zlib 26.04](../52606763322/26.04/zlib/build.jsonl) | 9.86 | 10.84 | 3.90 | 4.86 | 2.54× | 3.02× |
| [pugixml 24.04](../52606763322/24.04/pugixml/build.jsonl) | 41.44 | 43.74 | 13.12 | 16.08 | 3.11× | 3.57× |
| [pugixml 26.04](../52606763322/26.04/pugixml/build.jsonl) | 45.56 | 48.54 | 14.93 | 18.17 | 3.03× | 3.49× |
| [fmt 24.04](../52606763322/24.04/fmt/build.jsonl) | 38.73 | 39.55 | 34.27 | 26.66 | 1.13× | 2.44× |
| [fmt 26.04](../52606763322/26.04/fmt/build.jsonl) | 60.30 | 62.33 | 53.40 | 42.30 | 1.14× | 2.48× |

Priming helped time to the first result more than total elapsed time on fmt. A previous [experiment](https://github.com/imraghavojha/owndesk/actions/runs/52602884283) queued **every** build with four workers per build. With ccache this shortened zlib batches from [8.63 to 3.38 s](../52602884283/24.04/zlib/build.jsonl) and [6.83 to 2.68 s](../52602884283/26.04/zlib/build.jsonl). On fmt that queue took [61.32 s versus 42.87 s](../52602884283/24.04/fmt/build.jsonl) and [94.43 s versus 68.82 s](../52602884283/26.04/fmt/build.jsonl) despite cutting CPU time by more than half. A [memory shortage](../scheduling/memory.md) can still justify a full queue.

## Two revisions, cold and warm

Each pair of workspaces now uses a different upstream revision. Each strategy builds four different edits with an empty cache, deletes the worktrees, then rebuilds at the same paths with the retained cache. **Shared** is a fourth strategy. After the first writer releases a source lock, followers can acquire shared locks and check the cache together. All other conditions are unchanged. The speedup column compares exclusive locks against ordinary ccache in matching cold rounds.

| Project and Ubuntu | Cache | Prime | Lock | Shared | Lock speedup | Warm cache | Warm lock |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [zlib 24.04](../52610447896/24.04/zlib/build.jsonl) | 6.47 | 4.99 | 3.87 | 4.08 | 1.71× | 0.83 | 0.79 |
| [zlib 26.04](../52610447896/26.04/zlib/build.jsonl) | 10.95 | 8.69 | 6.58 | 7.20 | 1.67× | 1.44 | 1.39 |
| [pugixml 24.04](../52611148968/24.04/pugixml/build.jsonl) | 42.88 | 32.13 | 23.54 | 25.70 | 1.82× | 2.31 | 1.42 |
| [pugixml 26.04](../52611148968/26.04/pugixml/build.jsonl) | 39.39 | 30.16 | 22.13 | 24.87 | 1.78× | 2.07 | 1.37 |
| [fmt 24.04](../52610447896/24.04/fmt/build.jsonl) | 38.69 | 35.42 | 27.23 | 28.93 | 1.42× | 1.14 | 0.97 |
| [fmt 26.04](../52610447896/26.04/fmt/build.jsonl) | 38.08 | 35.62 | 27.59 | 28.22 | 1.38× | 1.08 | 0.89 |

Exclusive locks won all 24 paired cold comparisons. The extra shared-lock mode did not improve cold times. Identical sources can still compile differently across worktrees and branches, so these results depend on how much the agents share. No launcher is installed by default.

## Verification

The three experiments cover 1,432 successful builds in the reported rows. Each workspace gets its own source tree, build products and unique edit. The driver checks all four final binaries are different and compares each with its own expected digest across strategies. C++ absolute and relative path builds are checked separately because `CCACHE_BASEDIR` can change embedded paths. In the mixed test the uncached build runs once to check correctness. It is excluded from paired comparisons.

* zlib varies the minigzip buffer size. All three test groups passed and the compressed output round-tripped through gzip and minigzip.
* pugixml adds a parser test. The two versions passed 965 and 957 tests per build.
* fmt adds a formatting test and verifies it ran. Each configuration passed 131–133 tests.

The [workflow](../.github/workflows/ci.yml) accepts `reuse`, `stagger` and `diverse`. The [mixed run](https://github.com/imraghavojha/owndesk/actions/runs/52610447896) completed zlib and fmt on both hosts. CMake 4 rejected the older pugixml configuration on Ubuntu 26.04. The table uses the [two pugixml reruns](https://github.com/imraghavojha/owndesk/actions/runs/52611148968) with a 3.5 policy floor on the old release. See the host files next to each result for the source revisions and compiler versions. All commands ran without network access after setup.

# Sharing CPU during numerical checks

The [candidate 0824f50](https://github.com/imraghavojha/owndesk/commit/0824f50581fa152002276fc5990881d02a27fc0f) sets `OPENBLAS_THREAD_TIMEOUT=12` only when more than one command can run in parallel and the caller has left the variable unset. This changes how long idle workers spin before sleeping. It keeps the library's thread count. The number is a shift parameter in [the OpenBLAS pthread implementation](https://github.com/OpenMathLib/OpenBLAS/blob/v0.3.30/driver/others/blas_server.c#L533-L537). It does not denote seconds. See [the runtime settings](https://www.openmathlib.org/OpenBLAS/docs/runtime_variables/).

This is a candidate for evaluation. Short checks may finish before the numerical job reaches its expensive phase. [An additional test](tail.py) pairs one image decomposition task with three quick checks to investigate that case. The combined branch retains the previous behavior.

[Two fresh boots](https://github.com/imraghavojha/owndesk/actions/runs/52622162025) of the [candidate](https://github.com/imraghavojha/owndesk/actions/runs/52622057656) passed 2,688 sandboxed tool operations and delivered all 24 file watcher events on [24.04](../52622162025/24.04/minimal/) and [26.04](../52622162025/26.04/minimal/). These are installation and regression checks.

## Exact runner comparison

The [workflow](https://github.com/imraghavojha/owndesk/blob/e35ead5f6d335646a05ae72f44e2b4cb1af44590/.github/workflows/ci.yml) applied the [measured patch](timeout.patch) to [57782b3](https://github.com/imraghavojha/owndesk/tree/57782b3ae606581810f892158fb124d71b2117ae). [The check](policy.py) verifies the resulting executable by SHA-256. For each of seven workloads we ran all six orders of three launchers on the same worker. Plain Bash starts each command in parallel and waits for every exit. The other two launchers use the original and updated `agent-check`. Two or four commands run on four virtual CPUs. Elapsed time and CPU time include process startup and shutdown. CPU comes from the full service cgroup. Program preparation and independent output comparison are outside the timed interval.

| Worker | Plain Bash s | Previous s | New s | Bash CPU s | Previous CPU s | New CPU s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Intel 24.04](../52621027107/24.04/host.txt) | 42.26 | 42.04 | 38.88 | 162.05 | 160.89 | 132.11 |
| [AMD 26.04](../52621027107/26.04/host.txt) | 126.58 | 125.75 | 50.20 | 479.94 | 475.65 | 165.23 |

Sums of 42 batches per launcher per worker. In [252 batches](https://github.com/imraghavojha/owndesk/actions/runs/52621027107) all 720 outputs reproduced the reference digest for their workload and worker. The Intel worker used NumPy 1.26.4 and SciPy 1.13.1. The AMD worker used NumPy 2.3.5 and SciPy 1.16.3. Each loaded two different OpenBLAS builds. These results do not isolate hardware, OS or library versions from one another. The workload totals depend on the chosen mix. This measures parallel checks and does not compare two complete operating systems.

| Workload | [24.04](../52621027107/24.04/policy.jsonl) old / new | [26.04](../52621027107/26.04/policy.jsonl) old / new | New faster out of 12 |
| --- | ---: | ---: | ---: |
| Four logistic regression fits | 1.16× | 3.75× | 12 |
| Two linear solves | 1.08× | 1.64× | 11 |
| Fit, search, photo conversion, solve | 1.10× | 2.03× | 12 |
| Small repeated products and search | 1.05× | 1.00× | 10 |
| Large products and search | 1.04× | 1.05× | 12 |
| Least squares and search | 1.07× | 1.10× | 12 |
| Two Git searches and two conversions | 0.99× | 1.00× | 3 |

Medians of paired elapsed-time ratios. Independent checks include convergence and accuracy on four folds of scikit-learn's digits dataset, known solutions to dense linear systems, matrix-vector checks, pixel output hashes and exact search output. The last row does not use Python linear algebra. Small differences there are consistent with run-to-run variation.

## Why leave single checks alone?

In [192 additional batches](https://github.com/imraghavojha/owndesk/actions/runs/52619273099) we forced the shorter wait for both standalone and parallel jobs. [The driver](bursts.py) measures both kernel time and the entire command, including interpreter startup. All four-process batches improved across 48 pairs. Single-process kernel time regressed for repeated 224 × 224 products and symmetric eigendecomposition, by about 6–13%. Total elapsed time for the single small-product task was nearly flat. A long-running calculation can still outlast a short companion. To keep the previous OpenBLAS behavior, run it directly or with `agent-check -j 1`. [24.04 records](../52619273099/24.04/bursts.jsonl) and [26.04 records](../52619273099/26.04/bursts.jsonl) include the independent checks and output digests.

The [earlier waiting study](https://github.com/imraghavojha/owndesk/actions/runs/52615745335) used a one-, two- or four-core quota. It measured the prior launcher with the default, minimum (4) and intermediate (12) OpenBLAS spin setting. All 432 batches on [24.04](../52615745335/24.04/nested.jsonl) and [26.04](../52615745335/26.04/nested.jsonl) were byte-identical to their local workload references. The intermediate value avoided forcing the shortest wait while retaining large savings under contention.

## Rejected changes

Reducing OpenMP and OpenBLAS thread counts together helped four concurrent model fits, but slowed unrelated workloads. In [the first study](https://github.com/imraghavojha/owndesk/actions/runs/52611757768), `OMP_NUM_THREADS=1` also changed `nproc`, which controlled make parallelism. The [two](../52611757768/24.04/nested.jsonl) [workers](../52611757768/26.04/nested.jsonl) needed about 2.6× as long for a build alongside three searches under a four-core quota.

Limiting OpenBLAS alone changed model probabilities. The [first run](https://github.com/imraghavojha/owndesk/actions/runs/52613908000) stopped on that discrepancy on 24.04. The [repeat](https://github.com/imraghavojha/owndesk/actions/runs/52614523266) preserved every comparison. All twelve single-thread four-fit batches on [one worker](../52614523266/24.04/nested.jsonl) missed the numerical tolerance of 1e-7 absolute and 1e-6 relative. One fold differed at 506 of 4,490 probabilities, with maximum absolute difference 0.00003123. Classes agreed. On the [other worker](../52614523266/26.04/nested.jsonl) all 96 batches passed. Those twelve misses are failures. The candidate leaves both thread-count variables alone.

# Sharing CPU during numerical checks

The [candidate 0824f50](https://github.com/imraghavojha/owndesk/commit/0824f50581fa152002276fc5990881d02a27fc0f) sets `OPENBLAS_THREAD_TIMEOUT=12` only when more than one command can run in parallel and the caller has left the variable unset. This changes how long idle workers spin before sleeping. It keeps the library's thread count. The number is a shift parameter in [the OpenBLAS pthread implementation](https://github.com/OpenMathLib/OpenBLAS/blob/v0.3.30/driver/others/blas_server.c#L533-L537). It does not denote seconds. See [the runtime settings](https://www.openmathlib.org/OpenBLAS/docs/runtime_variables/).

**Leave the automatic setting off.** Short checks can finish before a numerical job reaches its expensive phase. The candidate saved CPU but took longer in every pair of a follow-up test. For batches of long concurrent fits, try `OPENBLAS_THREAD_TIMEOUT=12 bin/agent-check 'python train.py' 'python evaluate.py'` with independent commands. Compare whole-batch time and output on the actual workload.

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

## A long job with short companions

[The follow-up](https://github.com/imraghavojha/owndesk/actions/runs/52623703328) runs the same two versions of the launcher on a fresh pair of workers. A [tiled image compression task](tail.py) reads scikit-learn's two test photographs, factors 90 channel blocks independently and reconstructs their rank-24 approximations. The other three checks read a gzip archive, search attribution text and run Python CLI help. All commands start in a common group with four CPUs. Each order ran six times per worker.

| Worker | Previous s | Candidate s | Paired slowdown | Previous CPU s | Candidate CPU s |
| --- | ---: | ---: | ---: | ---: | ---: |
| [24.04, EPYC 7763](../52623703328/24.04/tail.jsonl) | 0.623 | 0.728 | 16.7% | 2.229 | 1.174 |
| [26.04, EPYC 9V74](../52623703328/26.04/tail.jsonl) | 0.582 | 0.670 | 14.9% | 2.096 | 1.036 |

Medians of 12 batches per setting and worker. Slowdown is the median of within-pair ratios. All 24 pairs saved CPU and lost wall time. Every tile passed a numerical check against the sum of squares of discarded singular values. The complete output digest matched across settings on each host. [The first attempt](https://github.com/imraghavojha/owndesk/actions/runs/52623506551) failed to quote two dataset paths in the driver and produced no measurements.

## Why leave single checks alone?

In [192 additional batches](https://github.com/imraghavojha/owndesk/actions/runs/52619273099) we forced the shorter wait for both standalone and parallel jobs. [The driver](bursts.py) measures both kernel time and the entire command, including interpreter startup. All four-process batches improved across 48 pairs. Single-process kernel time regressed for repeated 224 × 224 products and symmetric eigendecomposition, by about 6–13%. Total elapsed time for the single small-product task was nearly flat. A long-running calculation can still outlast a short companion. [24.04 records](../52619273099/24.04/bursts.jsonl) and [26.04 records](../52619273099/26.04/bursts.jsonl) include the independent checks and output digests.

The [earlier waiting study](https://github.com/imraghavojha/owndesk/actions/runs/52615745335) used a one-, two- or four-core quota. It measured the prior launcher with the default, minimum (4) and intermediate (12) OpenBLAS spin setting. All 432 batches on [24.04](../52615745335/24.04/nested.jsonl) and [26.04](../52615745335/26.04/nested.jsonl) were byte-identical to their local workload references. The intermediate value avoided forcing the shortest wait while retaining large savings under contention.

## Rejected changes

Reducing OpenMP and OpenBLAS thread counts together helped four concurrent model fits, but slowed unrelated workloads. In [the first study](https://github.com/imraghavojha/owndesk/actions/runs/52611757768), `OMP_NUM_THREADS=1` also changed `nproc`, which controlled make parallelism. The [two](../52611757768/24.04/nested.jsonl) [workers](../52611757768/26.04/nested.jsonl) needed about 2.6× as long for a build alongside three searches under a four-core quota.

Limiting OpenBLAS alone changed model probabilities. The [first run](https://github.com/imraghavojha/owndesk/actions/runs/52613908000) stopped on that discrepancy on 24.04. The [repeat](https://github.com/imraghavojha/owndesk/actions/runs/52614523266) preserved every comparison. All twelve single-thread four-fit batches on [one worker](../52614523266/24.04/nested.jsonl) missed the numerical tolerance of 1e-7 absolute and 1e-6 relative. One fold differed at 506 of 4,490 probabilities, with maximum absolute difference 0.00003123. Classes agreed. On the [other worker](../52614523266/26.04/nested.jsonl) all 96 batches passed. Those twelve misses are failures. The candidate leaves both thread-count variables alone.

# Memory pressure during parallel builds

Four jobs on a small machine can spend much of a build waiting for memory. We tested the advice to [run one heavy build at a time](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/etc/t3os/AGENTS.md) with a shared Linux lock. It coordinates independent callers using the same lock. No scheduler or priority changes are required. Both systems can use the command.

## Experiment

The [workflow](../.github/workflows/ci.yml) boots clean Ubuntu Minimal guests with two virtual CPUs and 3 GiB of memory on separate hosted workers. The [setup script](../boot/memory.sh) adds a 2 GiB swap file to each disposable guest. Each batch runs in a new systemd unit with a memory cap and clean swap. We remove build outputs before every trial. Source and filesystem caches stay warm.

[The driver](../boot/memory.py) gives four jobs separate build directories for [fmt 11.2](https://github.com/fmtlib/fmt/tree/40626af88bd7df9a5fb80be7b25ac85b122d6c21). Each builds the Release `format-test` target with CMake, Ninja and GCC. Each runs the binary and checks the GoogleTest result. A fifth task runs read-only Git status and ripgrep about twice per second, checking every answer against an independent reference. Completion time includes waiting, the build and its tests. The lock covers only the build command.

The [first run](https://github.com/imraghavojha/owndesk/actions/runs/52586743343) and [repeat with failure reporting](https://github.com/imraghavojha/owndesk/actions/runs/52588723707) rotated the order through four blocks. Parallel uses two compiler jobs per build. Single uses one per build, with all four builds running. Locked queues four two-worker builds on a shared file with `flock`. Compressed uses parallel builds and enables zswap with the installed defaults. It was initially off on these guests.

## Under a shared 1,536 MiB cap

Each cell is a median of four batches on that worker. Time and CPU use seconds. Peak memory and peak swap use MiB. Probe is the median of per-batch p90 latencies in ms for a Git status and search pair. CPU includes the probes and tests. Probes run until the last job finishes, so longer batches include more of them.

| Guest | Mode | First | Mean finish | Last | CPU | Peak | Swap | Probe |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [24.04 A](../52586743343/24.04/minimal/memory.jsonl) | Parallel | 85.22 | 86.23 | 86.95 | 142.02 | 1536 | 1330 | 55.83 |
| | Single | 50.41 | 53.68 | 55.31 | 107.73 | 1536 | 850 | 40.07 |
| | Locked | 13.16 | 33.18 | 53.13 | 87.32 | 863 | 0 | 24.49 |
| | Compressed | 106.47 | 108.05 | 109.53 | 180.93 | 1536 | 1853 | 78.36 |
| [24.04 B](../52588723707/24.04/minimal/memory.jsonl) | Parallel | 138.20 | 139.45 | 140.94 | 208.45 | 1536 | 1388 | 82.82 |
| | Single | 65.36 | 71.94 | 74.65 | 138.78 | 1536 | 835 | 55.30 |
| | Locked | 17.67 | 44.29 | 70.85 | 114.84 | 858 | 0 | 34.59 |
| | Compressed | 139.26 | 141.38 | 142.26 | 237.47 | 1536 | 1838 | 107.29 |
| [26.04 B](../52588723707/26.04/minimal/memory.jsonl) | Parallel | 199.20 | 200.18 | 200.84 | 278.94 | 1536 | 1727 | 121.71 |
| | Single | 99.11 | 102.17 | 105.42 | 195.44 | 1536 | 1050 | 71.78 |
| | Locked | 25.77 | 63.99 | 102.23 | 146.47 | 914 | 0 | 34.12 |
| | Compressed | Failed 4/4 | — | — | — | — | — | — |

The 26.04 repeat recorded a kernel memory kill in all four compressed batches. [The log](https://github.com/imraghavojha/owndesk/actions/runs/52588723707/job/162724322092) identifies the compiler. We kept those failures. The [first 26.04 run](../52586743343/26.04/minimal/own.txt) stopped during the first compressed batch and retained only three preceding summaries. Those partial results are excluded from the table and totals.

Across the three complete result files, all 56 successful batches reproduced the same binary hashes per build directory within each guest. They include 224 builds, 29,184 passing tests and 10,625 verified probes. Worker speeds and compilers vary. Compare approaches on the same worker.

## When there is more room

With a 2,304 MiB cap the two batches per mode on 26.04 B took 110.57 seconds in parallel and 102.27 seconds queued. The gap shrank to 7.5%. At 1,536 MiB it was 49%. The cost of waiting is visible in [short TypeScript checks](../dependencies/suites.md). Use a shared lock for competing heavy builds when memory is tight. Do not serialize every command.

To reproduce, select `memory` in the workflow. The repeat uses [revision a0b45c8](https://github.com/imraghavojha/owndesk/tree/a0b45c8988a62597f69ffa4387c2873296374965/boot). This compares scheduling on the same OS and shows a benefit from applying T3 OS guidance. It does not show an advantage over a T3 OS user who already queues builds.

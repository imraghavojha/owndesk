# Competing agent and build work

We kept the T3 Code server and agent code unchanged at [5a750d1](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44). Its [server scope](https://github.com/pingdotgg/t3code/blob/5a750d1a8cbf7911424c0d3515eadaba4a784d44/apps/server/src/cloud/bootService.ts) had CPU and I/O weights of 1,000. The [agent parent](https://github.com/pingdotgg/t3code/blob/5a750d1a8cbf7911424c0d3515eadaba4a784d44/apps/server/src/process/agentScope.ts) had CPU weight 10. We sampled the cgroups to check these values during each run. The competing job used a user service under the same app slice. The job ran clean builds of [zlib](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf), requiring three upstream test successes per build. The four-CPU hosted workers used Ubuntu 24.04. Reproduce with [the driver](pressure.py) via `pressure` or `fixed` in the [manual workflow](../.github/workflows/ci.yml).

## Upstream time windows

[Run 52575563102](https://github.com/imraghavojha/owndesk/actions/runs/52575563102) used the pinned upstream quick benchmark, a real Claude CLI with a local model fixture and the normal agent scopes. For each row, start the job if present, measure the server and stop the job after the current build. The [summary](../52575563102/24.04/pressure.jsonl) includes 188 complete builds and 564 successful checks. The background job uses `make -j4`. Turn latencies are for the 20-thread window, and rates are turns per minute.

| Run | Build weight | Pipeline ms | 5 threads | 20 threads | Median ms | p90 ms | Builds/min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [idle1](../52575563102/24.04/idle1.json) | — | 1275 | 128.4 | 227.8 | 5555 | 6780 | — |
| [default1](../52575563102/24.04/default1.json) | 100 | 2160 | 104.6 | 142.2 | 7572 | 15089 | 16.07 |
| [equal1](../52575563102/24.04/equal1.json) | 10 | 2045 | 106.7 | 156.7 | 6937 | 11421 | 16.28 |
| [equal2](../52575563102/24.04/equal2.json) | 10 | 2020 | 104.4 | 154.3 | 7250 | 10344 | 16.68 |
| [default2](../52575563102/24.04/default2.json) | 100 | 2078 | 95.2 | 147.9 | 6604 | 15242 | 17.36 |
| [idle2](../52575563102/24.04/idle2.json) | — | 1261 | 125.6 | 237 | 5227 | 6442 | — |

Lowering the build weight to 10 improved the upper tail in these windows. The number of completed turns and builds varied by run, so this test alone cannot show an improvement at equal work.

## Same amount of work

[Run 52580519661](https://github.com/imraghavojha/owndesk/actions/runs/52580519661) applies a [patch to the benchmark driver only](fixed.patch). Each of five threads completes four editing turns, then each of 20 threads completes four. Start one independent job with 24 clean builds. A run ends once both the reporter and build job finish. Startup and shutdown count in the batch time. The reporter checks that every turn completed, received a Write result and left the exact 40-line file for the acknowledged call. It measures all turns from the start, including the first ones on new threads. The [summary](../52580519661/24.04/pressure.jsonl) has 800 verified edits and 576 upstream successes in 192 builds.

Each row includes the server benchmark's elapsed time, the background job's own elapsed time, total elapsed time and CPU used by the app slice including the reporter. The service and reporter overlap. Median and p90 apply to 20 editing threads. Each setting appeared twice in reverse order.

| Run | Weight | Make jobs | Server s | Build s | Batch s | CPU s | Median ms | p90 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [default1](../52580519661/24.04/default1.json) | 100 | 4 | 86.71 | 87.00 | 87.08 | 319.9 | 6254 | 11652 |
| [equal1](../52580519661/24.04/equal1.json) | 10 | 4 | 81.90 | 87.24 | 87.33 | 333.9 | 6439 | 10128 |
| [low1](../52580519661/24.04/low1.json) | 1 | 4 | 80.90 | 87.51 | 87.58 | 333.5 | 7303 | 8599 |
| [half1](../52580519661/24.04/half1.json) | 100 | 2 | 79.71 | 92.82 | 92.90 | 306.6 | 6031 | 10439 |
| [half2](../52580519661/24.04/half2.json) | 100 | 2 | 80.10 | 93.72 | 93.80 | 308.6 | 6439 | 10030 |
| [low2](../52580519661/24.04/low2.json) | 1 | 4 | 80.90 | 87.57 | 87.64 | 333.6 | 6879 | 8095 |
| [equal2](../52580519661/24.04/equal2.json) | 10 | 4 | 84.30 | 89.36 | 89.43 | 344.3 | 6646 | 10185 |
| [default2](../52580519661/24.04/default2.json) | 100 | 4 | 93.33 | 87.96 | 93.33 | 350.1 | 6068 | 13797 |

With weight 1 instead of 100, the mean of the two p90 values fell from 12.72 to 8.35 seconds. The mean of the medians rose from 6.16 to 7.09 seconds. Time for both jobs fell only 2.9%, from 90.20 to 87.61 seconds. Two make workers used less total CPU and extended the batch to 93.35 seconds. We chose no priority override. The counts are small and the simulated model includes pacing delays. These trials do not estimate user-visible gains on an arbitrary workload.

## Grader checks

[The first attempt](https://github.com/imraghavojha/owndesk/actions/runs/52579432989) rejected the first file. [A diagnostic run](https://github.com/imraghavojha/owndesk/actions/runs/52579965002) found that the per-request identifier differed by one digit. Using the last response sent for a turn was ambiguous. In the successful run 744 of 800 turns had multiple write offers. The grader now matches the acknowledged, successful tool call ID to the originating turn before checking all bytes. Neither failed run enters the performance results.

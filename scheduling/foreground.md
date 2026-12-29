# Keeping agent sessions responsive during builds

## In a shared CPU group

[Two workers](https://github.com/imraghavojha/owndesk/actions/runs/52619803445) ran a coding repair and a data analysis task while two jobs built zlib. With four CPUs visible and two CPUs of shared quota, giving both builds the same two eligible CPUs cut foreground time from 8.75 to 5.04 seconds on one worker and from 10.05 to 5.91 on the other. Both builds still completed. The combined batch time changed by less than 1% in that comparison.

This is a scheduling tradeoff. CPU affinity can put unrelated builds on the same physical core, and the best choice depends on topology, load and quota. At a four-CPU quota the affinity mask includes every available CPU. Lowering build priority then cuts the slowest calls at the cost of a higher median. These measurements do not justify changing CPU affinity or priority by default.

[The workflow](https://github.com/imraghavojha/owndesk/blob/28ea2ece166d3380a289f2367dc213ae40f6b1d7/.github/workflows/ci.yml) gives a transient service a quota of one, two or four CPUs and runs everything inside it. All four CPUs remain available to Codex. The build modes use the default, `nice -n 10`, `taskset` with the first quota-sized subset of allowed CPUs, or both. Each build runs `make` with [one worker per CPU of quota](https://github.com/imraghavojha/owndesk/blob/57782b3ae606581810f892158fb124d71b2117ae/bin/agent-capacity). The [driver](https://github.com/imraghavojha/owndesk/blob/28ea2ece166d3380a289f2367dc213ae40f6b1d7/shared/foreground.py) rotates the order of all four settings.

| Ubuntu | CPUs | Build setting | Foreground s | All work s | CPU s | Call p50 ms | Call p95 ms | Throttled periods |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [24.04](../52619803445/24.04/foreground.jsonl) | 1 | Default | 10.58 | 14.96 | 14.95 | 302.3 | 495.5 | 148.5 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 1 | Nice +10 | 10.45 | 14.86 | 14.91 | 306.6 | 488.6 | 147.5 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 1 | Affinity | 7.00 | 13.71 | 13.73 | 207.1 | 312.1 | 73 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 1 | Both | 6.95 | 13.94 | 13.78 | 211.4 | 313.7 | 76.5 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 2 | Default | 8.75 | 8.75 | 17.34 | 230.1 | 405.5 | 85 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 2 | Nice +10 | 8.04 | 8.84 | 17.63 | 210.7 | 317.8 | 87 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 2 | Affinity | 5.04 | 8.81 | 17.58 | 161.6 | 252.4 | 59 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 2 | Both | 4.87 | 8.70 | 17.35 | 157.1 | 213.4 | 60.5 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 4 | Default | 4.96 | 4.96 | 17.54 | 109.2 | 306.8 | 2.5 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 4 | Nice +10 | 4.05 | 4.61 | 18.08 | 113.0 | 155.3 | 1.5 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 4 | Affinity | 5.02 | 5.02 | 17.42 | 90.1 | 292.7 | 2 |
| [24.04](../52619803445/24.04/foreground.jsonl) | 4 | Both | 4.21 | 4.63 | 17.99 | 114.5 | 161.0 | 0.5 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 1 | Default | 13.31 | 17.60 | 17.29 | 399.2 | 591.3 | 171.5 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 1 | Nice +10 | 12.72 | 17.25 | 17.18 | 396.9 | 581.9 | 170.5 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 1 | Affinity | 8.38 | 16.01 | 15.90 | 285.7 | 401.2 | 88 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 1 | Both | 8.37 | 15.84 | 15.70 | 282.9 | 402.9 | 86.5 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 2 | Default | 10.05 | 10.05 | 20.06 | 299.3 | 510.6 | 99 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 2 | Nice +10 | 9.55 | 10.16 | 20.32 | 267.0 | 386.7 | 100 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 2 | Affinity | 5.91 | 10.08 | 20.19 | 194.3 | 292.3 | 73.5 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 2 | Both | 5.91 | 10.20 | 20.18 | 186.3 | 285.3 | 70.5 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 4 | Default | 5.72 | 5.72 | 20.32 | 125.5 | 357.3 | 2 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 4 | Nice +10 | 4.90 | 5.40 | 21.00 | 135.8 | 185.5 | 2 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 4 | Affinity | 5.86 | 5.86 | 20.58 | 113.5 | 361.5 | 1.5 |
| [26.04](../52619803445/26.04/foreground.jsonl) | 4 | Both | 4.82 | 5.37 | 21.02 | 133.6 | 191.8 | 2 |

## How to read the tables

Each row gives medians over four batches on the same host, except for call timings, which pool the 192 calls from those batches. The last column counts quota periods where Linux throttled the group. CPU seconds cover the entire group including both builds. Timing starts after the two source trees are configured. Foreground time ends after the Codex clients exit and the results are verified. All-work time includes any remaining build and its tests. The hosts used [Ubuntu 24.04](../52619803445/24.04/host.txt) and [Ubuntu 26.04](../52619803445/26.04/host.txt). Each reported an AMD EPYC 9V74 CPU.

Every batch ran two Codex app servers in sequence, alternating the task order. Each server handled two concurrent threads with three turns and four calls per turn. The [harness](../shared/trial.py) uses the pinned T3 OS shell hook, the real Codex 0.180.0 CLI and a local provider that supplies fixed actions. The coding sandbox permits workspace writes and the data sandbox is read-only. The test covers execution time and excludes model decisions and inference. Each of 4,608 calls passed. All 192 builds passed three upstream checks apiece and round-tripped their static library through the newly built compression tool. The archive digest was identical within each host.

## Named jobs alongside the T3 Code agent scope

[The second experiment](https://github.com/imraghavojha/owndesk/actions/runs/52624060528) repeats the workload with two real [`owndesk-job` services](https://github.com/imraghavojha/owndesk/blob/57782b3ae606581810f892158fb124d71b2117ae/bin/owndesk-job) in the user manager. The shared quota covers `app.slice`. A scope under `app-t3code-agents.slice` holds the Codex clients. Its parent has [T3 Code's CPU weight of 10](https://github.com/pingdotgg/t3code/blob/5a750d1a8cbf7911424c0d3515eadaba4a784d44/apps/server/src/process/agentScope.ts). This reproduces the CPU hierarchy without running the T3 Code server or setting its memory policy. Each build starts in a separate service under `app.slice` and records its actual control group and CPU weight. The driver checks the records, waits for both service results and reads each log before cleanup. The checks and compression round trips are unchanged.

| Ubuntu | CPUs | Build setting | Foreground s | All work s | CPU s | Call p50 ms | Call p95 ms | Throttled periods |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [24.04](../52624060528/24.04/services.jsonl) | 1 | Default | 11.93 | 18.04 | 18.08 | 394.6 | 573.4 | 178.5 |
| [24.04](../52624060528/24.04/services.jsonl) | 1 | CPU weight 10 | 12.31 | 18.02 | 17.98 | 395.6 | 586.4 | 179.5 |
| [24.04](../52624060528/24.04/services.jsonl) | 1 | Affinity | 7.72 | 16.30 | 16.33 | 216.4 | 386.0 | 81 |
| [24.04](../52624060528/24.04/services.jsonl) | 1 | Both | 7.80 | 16.38 | 16.39 | 273.4 | 387.8 | 81 |
| [24.04](../52624060528/24.04/services.jsonl) | 2 | Default | 10.67 | 10.67 | 21.06 | 82.2 | 1015.3 | 101.5 |
| [24.04](../52624060528/24.04/services.jsonl) | 2 | CPU weight 10 | 10.97 | 10.97 | 21.89 | 317.5 | 566.1 | 109 |
| [24.04](../52624060528/24.04/services.jsonl) | 2 | Affinity | 5.52 | 10.97 | 21.85 | 184.4 | 277.2 | 73.5 |
| [24.04](../52624060528/24.04/services.jsonl) | 2 | Both | 5.38 | 10.88 | 21.77 | 181.1 | 276.5 | 68 |
| [24.04](../52624060528/24.04/services.jsonl) | 4 | Default | 6.32 | 6.32 | 21.37 | 73.1 | 841.0 | 4 |
| [24.04](../52624060528/24.04/services.jsonl) | 4 | CPU weight 10 | 5.84 | 5.84 | 22.25 | 166.9 | 282.3 | 1.5 |
| [24.04](../52624060528/24.04/services.jsonl) | 4 | Affinity | 6.30 | 6.30 | 21.40 | 73.5 | 866.1 | 5 |
| [24.04](../52624060528/24.04/services.jsonl) | 4 | Both | 5.86 | 5.86 | 22.28 | 172.5 | 287.2 | 1 |
| [26.04](../52624060528/26.04/services.jsonl) | 1 | Default | 11.28 | 16.09 | 16.11 | 350.2 | 594.4 | 160.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 1 | CPU weight 10 | 11.52 | 16.20 | 16.22 | 379.0 | 587.0 | 161.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 1 | Affinity | 7.39 | 14.41 | 14.44 | 219.7 | 386.6 | 78.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 1 | Both | 7.54 | 14.77 | 14.77 | 222.5 | 392.6 | 78 |
| [26.04](../52624060528/26.04/services.jsonl) | 2 | Default | 9.18 | 9.18 | 18.13 | 80.3 | 905.7 | 87.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 2 | CPU weight 10 | 9.48 | 9.48 | 18.94 | 309.4 | 488.2 | 93.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 2 | Affinity | 5.23 | 9.39 | 18.75 | 179.4 | 278.9 | 67.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 2 | Both | 5.10 | 9.32 | 18.56 | 177.9 | 274.4 | 64 |
| [26.04](../52624060528/26.04/services.jsonl) | 4 | Default | 5.57 | 5.57 | 18.64 | 67.0 | 871.1 | 3.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 4 | CPU weight 10 | 5.09 | 5.09 | 19.06 | 165.1 | 263.9 | 1.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 4 | Affinity | 5.60 | 5.60 | 18.67 | 65.7 | 761.0 | 2.5 |
| [26.04](../52624060528/26.04/services.jsonl) | 4 | Both | 5.15 | 5.15 | 19.20 | 167.0 | 266.8 | 0.5 |

These [24.04](../52624060528/24.04/host.txt) and [26.04](../52624060528/26.04/host.txt) hosts reported an Intel Xeon Platinum 8573C and a Xeon 6973P-C respectively. The [workflow](https://github.com/imraghavojha/owndesk/blob/54c94907694f654f273864905d1c80005cabfc49/.github/workflows/ci.yml) selects `services`. **Default** gives each job the systemd weight of 100. **CPU weight 10** sets each job equal to the entire agent parent. **Affinity** limits the two builds to the same quota-sized CPU set. **Both** combines weight 10 with that mask. All 4,608 calls and 192 tested builds passed.

With two CPUs of quota, affinity alone reduced foreground time by 48% and 43%. It increased time until all work was done by 2.8% and 2.3%. P95 fell by roughly 70% while the median call took more than twice as long. At four CPUs the mask changed nothing. Giving each builder the lower weight reduced total time by about 8% and the p95 by more than 60%, but more than doubled median call latency. These are short scripted bursts. A foreground agent with long gaps between requests may experience a different tradeoff.

# Pre-build resource report

[agent-capacity at ed723e1](https://github.com/imraghavojha/owndesk/blob/ed723e1404a79ae81203897c47115a95a625774d/bin/agent-capacity) compared with the [T3 OS v0.0.8 pre-build checks](https://github.com/pingdotgg/t3os/blob/d40d76f0d684dceb67251a382da00bfffab57d78/stick/root/etc/t3os/AGENTS.md#L12-L16). The comparison runs both through a single Bash launch and uses the current filesystem for both disk checks. The commands produce different views. The baseline includes raw pressure details and host swap statistics. OwnDesk adds a cgroup CPU quota, I/O pressure and memory use at the ancestor nearest each limit.

The tests used transient user scopes with a 1.25-core quota, 192 MiB high threshold and 256 MiB maximum. Each pair alternates which command goes first. The numbers below are nearest-rank medians. CPU is the scope's `cpu.stat` delta, which excludes work by the external user systemd manager. Output is stdout, in bytes.

| Environment | Pairs | Commands | Elapsed ms | CPU ms | Bytes | Shows 256 MiB | Shows 1.25 cores |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| [Ubuntu 24.04 base](host.jsonl) | 84 | T3 OS recipe | 27.862 | 26.275 | 536 | 0 | 0 |
| | | OwnDesk | 11.345 | 11.270 | 221 | 84 | 84 |
| [Ubuntu 26.04.1 VM](guest.jsonl) | 64 | T3 OS recipe | 39.880 | 33.873 | 573 | 64 | 0 |
| | | OwnDesk | 13.783 | 14.576 | 220 | 64 | 64 |

These measurements concern one resource inspection. The VM used two virtual CPUs on the same physical host. No claim about speed across machines or full builds follows.

## Reproduction

Copy the executable to this directory as `capacity-awk` and run the following on a disposable Linux machine with cgroup v2 and a systemd user session.

```sh
systemd-run --user --scope --quiet -p CPUQuota=125% -p MemoryHigh=192M -p MemoryMax=256M -- \
  python3 -IB probe.py 64 > trials.jsonl
systemd-run --user --unit=owndesk-budget-nested-$$ --scope --quiet -p Delegate=yes \
  -p CPUQuota=125% -p MemoryHigh=192M -p MemoryMax=256M -- python3 -IB probe.py nested
```

The second check creates two children in its own delegated test scope. The builder has a 205 MiB hard limit. A sibling then allocates 92 MiB. The tighter remaining margin switches to the shared parent. The check passed on both systems. Reported usage includes filesystem cache and should not be treated as a forecast of allocatable memory.

## Choosing the worker count

[Run 52576448248](https://github.com/imraghavojha/owndesk/actions/runs/52576448248) measured two workloads with four independent commands each. Each batch ran in a fresh systemd service with a CPU quota, a private network and an unprivileged user. The [driver](quota.py) rotated through all six orders of one, two and four workers, across four quotas, on [Ubuntu 24.04](../52576448248/24.04/quota.jsonl) and [Ubuntu 26.04](../52576448248/26.04/quota.jsonl). Both workers exposed four CPUs. They had different processors. Compare policies on each host separately.

The first workload ran four test modules from a pinned [Flask checkout](https://github.com/pallets/flask/tree/7ee9ceb71e868944a46e1ff00b506772a53a4f1d). The second ran one test module alongside Python bytecode compilation, Git object verification and a compressed source archive. We checked each command's exit status, the exact test list from JUnit XML and the mixed workload's outputs. All 288 batches and 55,008 test results passed. These are repeated executions of 252 or 130 tests. Medians below are for the four test modules. Time includes dispatch and output handling. Peak memory is from the whole service.

| Host | Quota | nproc | 1 worker s | 2 workers s | 4 workers s | Capped MiB | 4 workers MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 24.04 | 100% | 4 | 4.011 | 4.115 | 6.158 | 50.7 | 150.0 |
| 24.04 | 150% | 4 | 4.007 | 2.774 | 4.099 | 85.4 | 149.8 |
| 24.04 | 200% | 4 | 3.995 | 2.126 | 3.127 | 85.8 | 149.8 |
| 24.04 | 400% | 4 | 3.995 | 2.125 | 1.771 | 149.8 | 149.8 |
| 26.04 | 100% | 1 | 3.527 | 3.495 | 5.166 | 50.8 | 152.2 |
| 26.04 | 150% | 2 | 3.182 | 2.329 | 3.263 | 86.7 | 152.4 |
| 26.04 | 200% | 2 | 3.299 | 1.743 | 2.408 | 86.9 | 152.2 |
| 26.04 | 400% | 4 | 3.269 | 1.747 | 1.398 | 152.3 | 152.3 |

Capping the concurrency at the quota rounded up saved 31–35% of elapsed time on the 24.04 worker below four CPUs, compared with the count from GNU coreutils 9.4. Mixed work saved only 3–5%. On 26.04, uutils 0.10.0 already returned the capped count. With four CPUs the four-module batch was fastest at four workers, though it consumed more CPU and memory than two workers.

The [two-tool branch](https://github.com/imraghavojha/owndesk/tree/4b88d5013e33ddd22c6cd20a9a60ed62de327e29) takes the lower of `nproc` and the visible CPU quota rounded up. An explicit `-j` still wins. A quota can be shared with other agents, and heavy builds may need less parallelism. These initial runs measured explicit worker counts, not the final default. Select `quota` in the [workflow](../.github/workflows/ci.yml) to repeat the sweep.

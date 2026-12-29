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

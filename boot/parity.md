# What OwnDesk gets from T3 OS

The reference is the [v0.0.8 release](https://github.com/pingdotgg/t3os/releases/tag/v0.0.8), commit [d40d76f](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78). Two installations serve different needs. On a dedicated machine, we can run the OwnDesk tools on the full upstream system. For a cloud VM, the headless profile installs a subset on Ubuntu. The smaller profile omits substantial functionality.

## Complete installation

[Run 52596191116](https://github.com/imraghavojha/owndesk/actions/runs/52596191116) used a fresh GitHub-hosted Ubuntu 24.04 KVM worker. The [release job](https://github.com/imraghavojha/owndesk/blob/4fe211d196b4d5ddc0a38d82c98f4048c0912215/.github/workflows/ci.yml) checked the release archive and package layer against SHA-256, built the personalized installer with disposable keys and ran [upstream's VM test](https://github.com/pingdotgg/t3os/blob/v0.0.8/tests/vm-install.sh). Only the test driver changed, to take a read-only inventory and then run the tools after the upstream PASS. The guest had 6 vCPUs, 10 GiB RAM and a 256 GiB virtual NVMe drive.

- Upstream passed including SSH, recovery from an incorrect clock, kernel, package health, services, authentication gate, XFS reflinks and hard links. Local and remote diagnostics agreed on all 52 statuses, including upstream's expected exceptions. The test uses no Tailscale key or personal account and stops short of the separate desktop registration step.
- After the upstream pass we [unpacked three OwnDesk tools](overlay.sh) in the test user's home and added them to PATH for the test commands. The [results](../52596191116/26.04/own.txt) include real Git, ripgrep, SQLite, Python virtual environments, scoped CPU limits and three zlib tests. Across separate SSH sessions, one named job finished and one deliberately returned 7. The status checks distinguished them, verified the logs and confirmed removal.
- [Before adding the tools](../52596191116/26.04/installed.jsonl), the guest had 1,188 installed packages and 60 detected commands. Linux was 7.3.0-27-generic. We measured 5.865 GB used on root, 4.946 GB on home and 1.239 GB on the T3 data volume. The 12.050 GB sum includes filesystem metadata. It excludes swap and counts each device once. [At boot](../52596191116/26.04/booted.jsonl) and [after the checks](../52596191116/26.04/final.jsonl) are additional snapshots. The latter includes test files. This is an integration test, not evidence of a smaller installation or faster responses.

## File watching in parallel worktrees

[Run 52597015963](https://github.com/imraghavojha/owndesk/actions/runs/52597015963) compared two fresh guests per Ubuntu release. Both used the same [lightweight package choices](compact.patch). The [second profile](limits.patch) borrowed the watch limits and the login and user service file limits from T3 OS. The [test](watches.py) launched recursive `inotifywait` processes in 12 separate full Git worktrees of [T3 Code](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44). Each needed 6,026 directory watches. Each registered listener had to receive a distinct source-file change. Git confirmed the added path and a clean checkout after removal.

| Ubuntu Minimal | Control watch limit | Control received | T3 settings received | Shell and service soft file limit |
| --- | ---: | ---: | ---: | --- |
| 24.04 | 22,497 | [3/12](../52597015963/24.04/minimal/base-watches.jsonl) | [12/12](../52597015963/24.04/minimal/own-watches.jsonl) | 1,024 → 65,536 |
| 26.04 | 23,289 | [3/12](../52597015963/26.04/minimal/base-watches.jsonl) | [12/12](../52597015963/26.04/minimal/own-watches.jsonl) | 1,024 → 65,536 |

All 18 failures reported exhaustion of the inotify watch limit. Raising it to 524,288 fixed this workload. The test does not establish a need for higher file descriptor or instance limits. The latter two match the reference for user processes. Both guests already allowed 1,048,576 memory maps. Both kept the distribution's unprivileged namespace policy. The control skips the C smoke test before the inventory, so these disk totals are unsuited to measuring the cost of the limit files. See [matched package inventories](coverage.md) for that comparison.

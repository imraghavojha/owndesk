# What OwnDesk gets from T3 OS

The reference is the [v0.0.8 release](https://github.com/pingdotgg/t3os/releases/tag/v0.0.8), commit [d40d76f](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78). Two installations serve different needs. On a dedicated machine, we can run the OwnDesk tools on the full upstream system. For a cloud VM, the headless profile installs a subset on Ubuntu. The smaller profile omits substantial functionality.

The [implementation map](source.md) follows the release from installer to shell hooks, jobs, resource limits, networking and updates. See [the measured effect of process notifications](waiting.md) on named jobs.

## Complete installation

[Run 52596191116](https://github.com/imraghavojha/owndesk/actions/runs/52596191116) used a fresh GitHub-hosted Ubuntu 24.04 KVM worker. The [release job](https://github.com/imraghavojha/owndesk/blob/4fe211d196b4d5ddc0a38d82c98f4048c0912215/.github/workflows/ci.yml) checked the release archive and package layer against SHA-256, built the personalized installer with disposable keys and ran [upstream's VM test](https://github.com/pingdotgg/t3os/blob/v0.0.8/tests/vm-install.sh). Only the test driver changed, to take a read-only inventory and then run the tools after the upstream PASS. The guest had 6 vCPUs, 10 GiB RAM and a 256 GiB virtual NVMe drive.

- Upstream passed including SSH, recovery from an incorrect clock, kernel, package health, services, authentication gate, XFS reflinks and hard links. Local and remote diagnostics agreed on all 52 statuses, including upstream's expected exceptions. The test uses no Tailscale key or personal account and stops short of the separate desktop registration step.
- After the upstream pass we [unpacked three OwnDesk tools](overlay.sh) in the test user's home and added them to PATH for the test commands. The [results](../52596191116/26.04/own.txt) include real Git, ripgrep, SQLite, Python virtual environments, scoped CPU limits and three zlib tests. Across separate SSH sessions, one named job finished and one deliberately returned 7. The status checks distinguished them, verified the logs and confirmed removal.
- [Before adding the tools](../52596191116/26.04/installed.jsonl), the guest had 1,188 installed packages and 60 detected commands. Linux was 7.3.0-27-generic. We measured 5.865 GB used on root, 4.946 GB on home and 1.239 GB on the T3 data volume. The 12.050 GB sum includes filesystem metadata. It excludes swap and counts each device once. [At boot](../52596191116/26.04/booted.jsonl) and [after the checks](../52596191116/26.04/final.jsonl) are additional snapshots. The latter includes test files. This is an integration test, not evidence of a smaller installation or faster responses.

## OwnDesk in the installer

[Run 52599454841](https://github.com/imraghavojha/owndesk/actions/runs/52599454841) built a second ISO with [the installer overlay](https://github.com/imraghavojha/owndesk/blob/6ea1e7e18d40a7f161b412e570e4f73c1c9144fd/tools/t3os.sh). The script pins the published release archive, verifies its digest and adds just three executables, their license and a shell guide. This test ran with disposable keys and the upstream installation ping off. It passed the upstream assertions and recorded the build as modified.

| Fresh installation after upstream tests | Installed packages | Commands found | Used GB, excluding swap |
| --- | ---: | ---: | ---: |
| [T3 OS 0.0.8](../52596191116/26.04/installed.jsonl) | 1,188 | 60 | 12.0498 |
| [With OwnDesk](../52599454841/26.04/installed.jsonl) | 1,188 | 63 | 12.0496 |

The difference is within normal filesystem variation. Both used 7.3.0-27-generic. Every previously found command was still present. The only extra matches were `agent-capacity`, `agent-check` and `owndesk-job`. The [test](integrated.sh) compared each installed executable to the checkout by SHA-256 without copying them after boot. It checked the modified history entry, the exact Codex configuration text and disabled shell snapshots, the Claude guidance and then [build, failure and logout behavior](../52599454841/26.04/own.txt). Three [first requests](../52599454841/26.04/guidance.jsonl) from the installed Codex CLI to a loopback model each contained one copy of the T3 advice, OwnDesk guide and the project note. This covered default settings, a custom Codex home and ignoring user configuration. We did not sign in to either agent or run the Claude model.

## File watching in parallel worktrees

[Run 52597015963](https://github.com/imraghavojha/owndesk/actions/runs/52597015963) compared two fresh guests per Ubuntu release. Both used the same [lightweight package choices](compact.patch). The [second profile](limits.patch) borrowed the watch limits and the login and user service file limits from T3 OS. The [test](watches.py) launched recursive `inotifywait` processes in 12 separate full Git worktrees of [T3 Code](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44). Each needed 6,026 directory watches. Each registered listener had to receive a distinct source-file change. Git confirmed the added path and a clean checkout after removal.

| Ubuntu Minimal | Control watch limit | Control received | T3 settings received | Shell and service soft file limit |
| --- | ---: | ---: | ---: | --- |
| 24.04 | 22,497 | [3/12](../52597015963/24.04/minimal/base-watches.jsonl) | [12/12](../52597015963/24.04/minimal/own-watches.jsonl) | 1,024 → 65,536 |
| 26.04 | 23,289 | [3/12](../52597015963/26.04/minimal/base-watches.jsonl) | [12/12](../52597015963/26.04/minimal/own-watches.jsonl) | 1,024 → 65,536 |

All 18 failures reported exhaustion of the inotify watch limit. Raising it to 524,288 fixed this workload. The test does not establish a need for higher file descriptor or instance limits. The latter two match the reference for user processes. Both guests already allowed 1,048,576 memory maps. Both kept the distribution's unprivileged namespace policy. The control skips the C smoke test before the inventory, so these disk totals are unsuited to measuring the cost of the limit files. See [matched package inventories](coverage.md) for that comparison.

## Shipped cloud profile

[Run 52599636840](https://github.com/imraghavojha/owndesk/actions/runs/52599636840) booted the [committed configuration](https://github.com/imraghavojha/owndesk/blob/6ea1e7e18d40a7f161b412e570e4f73c1c9144fd/tools/cloud-init.sh) without trial patches. SHA-256 of the cloud-init input before adding the disposable SSH key was `eb32ccdefe5a390b7efd9ce1e079a7a188f58252436b0956a7cd8d2fc406d77c`. The driver checked each installed file against the generated data. This profile keeps the existing map limit. For both guests the user service soft file limit was 65,536 and the host retained its namespace restriction.

| Ubuntu Minimal | Initial root GB | Packages | Watches observed | T3 OS shell s | OwnDesk shell s | Verified calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [24.04](../52599636840/24.04/minimal) | 1.304 | 385 | 12/12 | 39.229 | 39.090 | 1,344 |
| [26.04](../52599636840/26.04/minimal) | 1.513 | 410 | 12/12 | 41.842 | 41.793 | 1,344 |

The first measurement includes the zlib source checkout, before its build, watcher fixtures or client installation. Both guests then passed the zlib checks, 12 listeners, and the two SSH job cases. In the first case logout removed the units and the status command correctly rejected missing work. After enabling lingering, the returning user observed one completed build and one deliberate exit 7. Both guests ran Codex's own sandbox check without further AppArmor changes. A write to the workspace succeeded and a write outside it was denied.

The final two timing columns sum 24 matched [cohorts](client.py) per shell configuration on each guest. An actual Codex CLI replayed fixed requests against a loopback provider with one, two and four fresh sessions. The release hook with snapshots off and the regular shell were within 0.4% on both guests. This test holds the commands fixed. It does not test whether model guidance causes agents to choose better commands. Use the `confirm` suite in [the workflow at bd605dd](https://github.com/imraghavojha/owndesk/blob/bd605dd7224e8a1bd89282df56583b979a3929f8/.github/workflows/ci.yml).

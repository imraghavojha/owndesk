# Time to observe a completed job

[Ubuntu 24.04](../52605826624/24.04/minimal/host.txt) and [Ubuntu 26.04](../52605826624/26.04/minimal/host.txt) ran the same [three waiters](waiting.py) on each real transient systemd user service. The clock starts at the manager's `ExecMainExitTimestampMonotonic` and stops after the status command exits. The waiters were launched together in shuffled order. This measures time to learn the result. The command itself runs only once per comparison.

| Guest | Wait method | Median lag ms | Max lag ms | Median CPU ms | Switches in a 2 s wait |
| --- | --- | ---: | ---: | ---: | ---: |
| 24.04 | One-second poll | 624.5 | 862.5 | 14.2 | 20 |
| 24.04 | tail every 50 ms | 25.0 | 57.9 | 15.9 | 55 |
| 24.04 | Process descriptor | 10.0 | 12.9 | 25.7 | 13 |
| 26.04 | One-second poll | 637.9 | 874.3 | 18.5 | 22 |
| 26.04 | tail every 50 ms | 19.6 | 26.6 | 23.3 | 62 |
| 26.04 | Process descriptor | 15.2 | 18.4 | 27.8 | 15 |

The first three metrics use 32 completed jobs per guest. The final column counts median voluntary context switches across eight timeouts per guest. CPU includes the waiter and its subprocesses. Using Python to open the process descriptor cost about 9–12 ms extra CPU on short completed jobs. It avoided continuous polling during long waits. The event only wakes the waiter. The final systemd state determines the result.

All 240 observations matched the expected return codes and retained exit statuses. Each guest ran eight repetitions of success, exit 7, SIGTERM, a verified gzip round trip and a wait timeout. The test also checked missing services, duplicate names, cleanup, argument quoting and logs. Logout and lingering are covered in [the separate SSH experiment](README.md#named-jobs-on-the-three-tool-profile).

[Run 52605826624](https://github.com/imraghavojha/owndesk/actions/runs/52605826624) used the `waiting` suite at [bebac31](https://github.com/imraghavojha/owndesk/blob/bebac31554627815360a3555dab6d7b8ee230d5e/.github/workflows/ci.yml). It applied the [event](event.patch) and [tail](tail.patch) alternatives to [the baseline](https://github.com/imraghavojha/owndesk/blob/6ea1e7e18d40a7f161b412e570e4f73c1c9144fd/bin/owndesk-job). The records for [24.04](../52605826624/24.04/minimal/waiting.jsonl) and [26.04](../52605826624/26.04/minimal/waiting.jsonl) include both the elapsed time and CPU cost of each observation. [OwnDesk adopted the event version](https://github.com/imraghavojha/owndesk/commit/0d9b73307b820a9a020dc5ac7b1634e34e8ab1f2).

## Collect several jobs at once

[One call](https://github.com/imraghavojha/owndesk/commit/f3abe29d510c49a4af22a77aaef2ff90715f87e1) now takes multiple names. For example, `owndesk-job status build lint docs test --wait 60` waits up to a minute for the group. It prints each unit's name, state and exit code. The command returns 124 while a job is still running and returns 1 if a completed group includes a missing job, a failure or a signal.

[Run 52664925557](https://github.com/imraghavojha/owndesk/actions/runs/52664925557) timed status collection after four successful jobs. These checked a gzip round trip, a SQLite query, a Git diff and a file digest. Each release ran 12 trials per configuration on a four-vCPU guest. The [driver](team.py) shuffled the order and verified the output for every job in every trial.

| Median ms | [24.04](../52664925557/24.04/minimal/team.jsonl) | [26.04](../52664925557/26.04/minimal/team.jsonl) |
| --- | ---: | ---: |
| Original command, one job | 8.19 | 8.71 |
| Updated command, one job | 8.40 | 8.86 |
| Four commands, shell loop | 32.39 | 36.40 |
| Four commands in parallel | 17.76 | 20.30 |
| One command, four jobs | 11.93 | 13.81 |

The group call won all 24 comparisons against the parallel shell. It saves shell and systemctl launches. The median cost of collecting a single job rose by 0.15–0.21 ms. Execution of the underlying jobs, agent decisions and transport are outside this timer.

The [pinned workflow](https://github.com/imraghavojha/owndesk/blob/360fa08bf0022d5f4b27d411b9b655d0d546bad9/.github/workflows/ci.yml) takes `team`. It applies [the change](team.patch) to the previous installation in a separate directory, tests it, then compares it to the unchanged installed tool.

## Jobs across a disconnect

[Private workers](https://github.com/imraghavojha/owndesk/commit/1b875716e19a6e9ed6373f38653355dbc3c5e071) enable user lingering for the Ubuntu account during first boot. This lets a build continue without an open SSH connection. It also keeps that account’s systemd user manager running. The generic cloud profile leaves the choice to the operator.

[Run 52665873429](https://github.com/imraghavojha/owndesk/actions/runs/52665873429) booted four new Ubuntu Minimal guests. For each release a control used the previous profile and a second worker enabled lingering. The [driver](linger.sh) closed the SSH master, waited 32 seconds, then connected again. In each control the jobs had disappeared. Both updated workers kept their [jobs](jobs.sh) and logs. One job passed three zlib tests and a compression round trip. The other deliberately exited with code 7. Group status returned 1 with the correct individual outcomes. Cleanup passed on all four.

Use the [pinned workflow](https://github.com/imraghavojha/owndesk/blob/f1e46c8682b8ba97f0e8e5a1cdc5e2796e027b78/.github/workflows/ci.yml) with `linger`. Compare the results for [Ubuntu 24.04](../52665873429/24.04/minimal/linger.txt) and [26.04](../52665873429/26.04/minimal/linger.txt). A reboot still ends these transient jobs.

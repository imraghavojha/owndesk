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

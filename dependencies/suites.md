# Sharing CPU across four checkouts

Four linked worktrees each ran the same five upstream test files using the stock test runner. Each batch ran in a fresh cgroup on a hosted Ubuntu 24.04 worker with four virtual CPUs. Limits were four CPUs with 8 GiB or two CPUs with 3 GiB. The reference check in each worktree established identical test counts, names and statuses. Successful trials must match the reference digest and leave tracked files clean. The [workflow](../.github/workflows/ci.yml) fails a job if even one checkout fails. The results below keep failed attempts, including their durations. First and last measure completion of attempts, including any queue wait. They do not measure time to get four passing runs after retries.

## One or four at a time

[Run 52592611901](https://github.com/imraghavojha/owndesk/actions/runs/52592611901) tested four schedules in balanced order. [The driver](https://github.com/imraghavojha/owndesk/blob/5cab69a641548fb23bf0891e983a5ca737fc4c0f/dependencies/suites.py) ran four commands at once or queued them with a common advisory lock. Each used either stock worker settings or one internal test worker. The table uses stock settings and medians of four batches. RAM is cgroup peak including charged cache. The CPU column is aggregate CPU seconds.

| Project | CPUs | At once | Pass / 16 | First s | Mean finish s | Last s | CPU s | RAM MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [T3 Code](../52592611901/24.04/dependencies/suites.jsonl) | 4 | 4 | 16 | 3.18 | 3.79 | 4.27 | 13.93 | 966 |
| T3 Code | 4 | 1 | 16 | 1.14 | 3.44 | 5.46 | 12.24 | 304 |
| T3 Code | 2 | 4 | 16 | 5.79 | 6.60 | 7.20 | 14.07 | 778 |
| T3 Code | 2 | 1 | 16 | 1.70 | 4.84 | 7.40 | 11.20 | 233 |
| [Vue](../52592611901/24.04/vue/suites.jsonl) | 4 | 4 | 14 | 2.71 | 2.75 | 2.79 | 10.08 | 1067 |
| Vue | 4 | 1 | 16 | 0.96 | 2.38 | 3.78 | 8.48 | 304 |
| Vue | 2 | 4 | 12 | 4.91 | 4.96 | 4.98 | 10.02 | 846 |
| Vue | 2 | 1 | 16 | 1.35 | 3.34 | 5.32 | 7.88 | 221 |

All 128 T3 Code checkouts matched the 197-test reference. On Vue, 14 of 64 concurrent attempts failed upstream timing assertions in reactivity tests, six at stock settings and eight with one internal worker. All 64 queued runs matched the 166-test reference. See [failure output](https://github.com/imraghavojha/owndesk/actions/runs/52592611901/job/162737719633). No thresholds changed. Queuing reduced peak memory and returned the first result earlier. It extended the batch, particularly with four CPUs. This is a poor default for independent light checks.

## Two at a time and a lock shared by Git worktrees

[Run 52594324751](https://github.com/imraghavojha/owndesk/actions/runs/52594324751) repeated the stock and queued cases on new workers, this time checking that the lock resolved to Git's common directory from each checkout. Each test command had its own checkout. We added a pool of two test commands and ran that pool both at stock settings and with one internal worker. The table uses the same definitions as above and shows stock internal settings.

| Project | CPUs | At once | Pass / 16 | First s | Mean finish s | Last s | CPU s | RAM MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [T3 Code](../52594324751/24.04/dependencies/suites.jsonl) | 4 | 4 | 16 | 3.56 | 4.15 | 4.53 | 15.29 | 998 |
| T3 Code | 4 | 2 | 16 | 1.90 | 3.52 | 5.17 | 14.13 | 510 |
| T3 Code | 4 | 1 | 16 | 2.42 | 3.79 | 5.74 | 13.32 | 288 |
| T3 Code | 2 | 4 | 16 | 6.38 | 7.18 | 7.73 | 15.21 | 789 |
| T3 Code | 2 | 2 | 16 | 2.67 | 4.74 | 6.89 | 12.76 | 405 |
| T3 Code | 2 | 1 | 16 | 2.69 | 5.43 | 8.30 | 12.18 | 235 |
| [Vue](../52594324751/24.04/vue/suites.jsonl) | 4 | 4 | 6 | 3.44 | 3.55 | 3.65 | 13.36 | 1076 |
| Vue | 4 | 2 | 15 | 1.93 | 2.90 | 3.90 | 12.49 | 545 |
| Vue | 4 | 1 | 16 | 1.29 | 3.17 | 5.05 | 11.25 | 306 |
| Vue | 2 | 4 | 6 | 6.48 | 6.56 | 6.63 | 13.30 | 814 |
| Vue | 2 | 2 | 11 | 2.88 | 4.35 | 5.82 | 11.64 | 428 |
| Vue | 2 | 1 | 16 | 1.76 | 4.36 | 6.95 | 10.25 | 221 |

All 128 T3 Code runs matched again. With two CPUs, two at a time used roughly half the peak memory and ended the batch sooner. With four CPUs it took longer. On Vue, two at a time with one internal worker passed 16/16 with four CPUs and 5/16 with two. Even with smaller pools, [the same 30 ms timing assertion](https://github.com/imraghavojha/owndesk/actions/runs/52594324751/job/162743627283) accounted for all 37 failures. Both queued groups passed. The [driver](suites.py) times the queue from when all four clients have work ready. This describes a burst of simultaneous demand. It doesn't predict how often separate agents will issue expensive commands at the same moment.

# Headless agent measurements

Reproduction data for [OwnDesk](https://github.com/imraghavojha/owndesk). These measurements compare client configurations on the same Linux worker. Both run the real Codex CLI 0.180.0. A local Responses endpoint supplies fixed calls. The scripted replays use synthetic inputs.

## Paired replays

| Run | Harness | Access modes | Verified calls |
| --- | --- | --- | ---: |
| [52542565549](https://github.com/imraghavojha/owndesk/actions/runs/52542565549) | [4f24f25](https://github.com/imraghavojha/owndesk/tree/4f24f251b37347441ce85ea70f715580fe2d35a3/bench/agents) | Sandboxed | 6,048 |
| [52544496256](https://github.com/imraghavojha/owndesk/actions/runs/52544496256) | [c093822](https://github.com/imraghavojha/owndesk/tree/c09382250c2e310e7eb2d3d4a33b4e4c06c38ccb/bench/agents) | Sandboxed and full access | 12,096 |

Each directory has the source and upstream SHAs, CPU and OS information, individual call and session results and a summary. Re-score the raw data with the exact harness version listed for the run. From the evidence checkout, verify file integrity with `sha256sum -c SHA256SUMS`.

```sh
git -C /path/to/owndesk show c093822:bench/agents/score.py | \
  python3 - 52544496256/24.04/raw.jsonl | diff - 52544496256/24.04/summary.jsonl
```

The T3 OS arm uses v0.0.8's Bash hook and Codex shell settings. A second arm uses stock Codex. The workspace arm uses the optional OwnDesk tools. Each combination has six rounds with the same inputs in all orders. Each client runs 12 checks in its own directory. `speedup` is the median paired ratio of elapsed times from first launch to last exit, relative to the T3 OS arm. A value of 1.25 means 20% less time. CPU time includes the whole cgroup. Six samples provide a poor estimate of tail latency. The reported cohort p95 is the sample maximum.

On the two-mode run the full-access coding ratio was 1.16–1.18 on the 24.04 worker and 1.34–1.43 on the 26.04 worker. The former missed the 20% target. Different runner hardware and software prevent attributing the difference to the OS release alone. This measures tool execution and client overhead. [Live trials](live/README.md) include inference, approvals and the model's choice of actions.

## Repository scans

[Run 52550270741](https://github.com/imraghavojha/owndesk/actions/runs/52550270741) used [20221ae](https://github.com/imraghavojha/owndesk/tree/20221aec4964174dfc2f5d0d685b64739f951859/bench/agents) and Git 2.56.1 on two hosted workers. All 4,860 outputs agreed. The first record of each file pins the project commit. The last record must confirm 810 verified outputs.

Each cell below sums 270 calls and, where applicable, the time until the monitor reported ready. The CPU column includes daemon work. A status operation that can refresh the index always precedes diff statistics and a status read with optional locks disabled. Timing starts after cloning and configuration.

| Worker | Checkout | Stock wall, s | Monitor wall, s | Monitor and untracked cache wall, s | CPU for the same three settings, s |
| --- | --- | ---: | ---: | ---: | --- |
| 24.04 | [django](52550270741/24.04/django.jsonl) | 5.107 | 4.449 | 1.535 | 7.340 / 4.554 / 1.646 |
| 24.04 | [owndesk](52550270741/24.04/owndesk.jsonl) | 0.976 | 0.464 | 0.422 | 0.934 / 0.449 / 0.395 |
| 24.04 | [t3code](52550270741/24.04/t3code.jsonl) | 18.465 | 13.179 | 6.253 | 30.194 / 13.414 / 6.416 |
| 26.04 | [django](52550270741/26.04/django.jsonl) | 8.686 | 7.511 | 2.313 | 11.775 / 7.253 / 2.064 |
| 26.04 | [owndesk](52550270741/26.04/owndesk.jsonl) | 1.118 | 0.866 | 0.544 | 1.057 / 0.659 / 0.538 |
| 26.04 | [t3code](52550270741/26.04/t3code.jsonl) | 26.338 | 20.138 | 8.090 | 45.759 / 20.244 / 7.526 |

The T3 Code checkout took 6,074 inotify watches per monitor. The combined setting used 3.5–3.6 MiB proportional memory per monitor as measured with both monitors running. Concurrency multiplies the number of watches. The data compares Git settings on each runner. It does not measure the speed of T3 Code or T3 OS. These settings remain opt-in. A separate local experiment with the untracked-file cache alone produced stale status after a directory became empty. That configuration is excluded from the three tested settings.

## Pre-build resources

[Pre-build resource checks](capacity/README.md) include 148 paired comparisons and an integration test with sibling jobs under a shared CPU and memory budget. The raw files record elapsed time, CPU, output size and whether each limit was visible.

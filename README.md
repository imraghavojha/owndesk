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

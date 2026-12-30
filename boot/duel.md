# Matched installations on two hosts

[Run 52656415731](https://github.com/imraghavojha/owndesk/actions/runs/52656415731) installed [T3 OS 0.0.8](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78) and the [OwnDesk headless worker](https://github.com/imraghavojha/owndesk/tree/0ca5bc10489ab45f81203f902b168a9636aa6240) on each host. On an EPYC 9V74, [OwnDesk ran first](../52656415731/26.04/own-first). On an EPYC 7763, [T3 OS ran first](../52656415731/26.04/release-first). Each Ubuntu 26.04 guest used six vCPUs and 10 GiB of memory. T3 OS used its own VM installation test and release image. OwnDesk used its Ubuntu Minimal launcher. The installer differences include the virtual disk controllers, filesystems, kernel versions, policies and running services. The test cannot attribute the difference to one setting.

## Codex tool calls

Both installations completed all 1,920 operations per system across 1,200 requests each. Each median covers eight sessions, four on each host. Times are milliseconds for 12 operations per agent. The clock for turns spans three successive turns after the threads open. The clock for total elapsed time starts just before launching Codex and ends after the last turn, before shutdown. The reduction column uses median turn time relative to T3 OS.

| Work | Agents | Calls per agent | T3 OS turns | OwnDesk turns | Reduction | T3 OS total | OwnDesk total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Coding | 1 | 12 | 1,217.5 | 859.6 | 29.4% | 1,448.1 | 1,081.6 |
| Coding | 4 | 12 | 2,352.5 | 1,688.2 | 28.2% | 2,691.3 | 2,060.8 |
| Analysis | 1 | 12 | 1,247.9 | 928.2 | 25.6% | 1,454.8 | 1,177.1 |
| Analysis | 4 | 12 | 2,382.1 | 1,736.4 | 27.1% | 2,606.4 | 1,970.9 |
| Coding | 1 | 3 | 563.5 | 418.8 | 25.7% | 848.6 | 656.9 |
| Coding | 4 | 3 | 1,128.1 | 874.6 | 22.5% | 1,480.0 | 1,236.7 |
| Analysis | 1 | 3 | 475.3 | 339.6 | 28.6% | 693.8 | 573.9 |
| Analysis | 4 | 3 | 966.2 | 724.8 | 25.0% | 1,183.8 | 942.7 |

The full elapsed-time reduction ranges from 16.4% to 25.3%. Grouping compatible operations saved more time on both systems than switching systems. Four threads share one app-server. The installed Codex client is 0.180.0 on all four guests. Per-run homes start with the shell skeleton and a fresh Codex directory. A cached T3 OS notice avoids a network request. Optional integrations are off. The [driver](../shared/trial.py) answers Responses API requests locally with fixed calls and checks status and expected output. Coding runs with workspace writes and analysis with read-only access. These measurements exclude model inference, connection latency to a hosted model and human decisions. Identical scripted outputs cannot establish higher model accuracy. See [live trials](../live/README.md) for a different question.

## Editing a large project

The [second workload](branches.py) starts at a local copy of [T3 Code](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44). Each worker creates a checkout, adds an assertion, confirms the intended test failure and edits an error diagnostic in the Codex workspace-write sandbox. It exports a patch tested in a clean checkout. The harness checks its bytes and reconstructs the Git tree in an independent index. All 100 patches matched. The regular Git workflows run on both systems. They can use a plain diff because both files are tracked. The general OwnDesk exporter also supports new files and verifies the complete Git tree before running tests.

| Method | Agents | T3 OS s | OwnDesk s |
| --- | ---: | ---: | ---: |
| Git, full trees | 1 | 13.156 | 13.428 |
| Git, full trees | 4 | 44.748 | 30.974 |
| Git, both trees sparse | 1 | 0.831 | 1.002 |
| Git, both trees sparse | 4 | 1.336 | 1.494 |
| OwnDesk scoped export | 1 | — | 1.241 |
| OwnDesk scoped export | 4 | — | 2.081 |

Times are medians of four batches through the checked export, excluding the harness's extra verification and cleanup. The checkout and clean verification use the same scope for each sparse row. T3 OS was faster for both sparse Git comparisons. For full checkouts, the result changed with concurrency. This run used the native Git commands before the new worktree launcher.

## Footprint and coverage

The worker used 1.90 GB and 410 packages after the Codex installation. T3 OS used 12.35–12.36 GB and 1,188 packages. This counts used filesystem blocks after sync on distinct mounted working, system and boot volumes. Filesystem metadata counts, swap and downloaded host images do not. OwnDesk deliberately omits the preinstalled desktop, multiple agent clients, additional language stacks and machine management provided by T3 OS. The numbers describe the two delivered configurations. Do not interpret them as a same-feature size comparison.

## Reproduce

Run the [pinned workflow](https://github.com/imraghavojha/owndesk/blob/62e08bc980cb659ebe24d4adb07f4f75011ef192/.github/workflows/ci.yml) with the `duel` suite on disposable hosted runners. [Guest setup](duel.sh) records the installed versions and verifies the client before starting [the replay](native.py). Each order includes `host.txt`, `installed.jsonl`, `disk.jsonl`, `native.jsonl` and `branches.jsonl` under `own` and `release`. Group native rows by task, agents and arm, then take the median of `turn_ms` or `wall_ms`. For edits, group by mode and n, then take the median of `total_s`. Packages and external installers can change over time.

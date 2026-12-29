# What an unused tool costs

Twelve Codex threads starting together ran twelve T3 OS desktop helpers before the first desktop request. When one thread finished a shell turn before the others started in **the same directory**, the other eleven helpers stayed asleep until first use. With separate worktrees the cost remained. Keep per-project working directories. T3 OS uses them [to label displays and start applications](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/lib/t3os/desktop_mcp.py).

## Does startup order matter?

[Five rounds](../52617753138/26.04/resident/resident.jsonl) in balanced start order, 12 sessions in one fresh app server per row per round, 1,215 verified requests. The [guest](../52617753138/26.04/resident/host.txt) ran the installation from [57782b3](https://github.com/imraghavojha/owndesk/tree/57782b3ae606581810f892158fb124d71b2117ae) including T3 OS v0.0.8, Python 3.14.4 and Codex CLI 0.180.0. The app server reported both connection sharing and lazy stdio startup enabled by default.

| Schedule | Directories | Workers before | Tool PSS before, MiB | Process group PSS before, MiB | First tool turn, ms | Workers after |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Together | Separate | 12 | 84.8 | 262.1 | 313 | 12 |
| Together | Same | 12 | 84.8 | 262.2 | 302 | 12 |
| First thread did work | Separate | 12 | 84.8 | 262.0 | 321 | 12 |
| First thread did work | Same | 1 | 7.8 | 182.1 | 594 | 12 |
| First thread did work, two client features off | Same | 12 | 84.8 | 260.8 | 306 | 12 |

Medians. The before sample follows the first shell turn across all sessions. With a populated catalog in the same directory, all workers responded when needed. After that call the twelve helpers took 85.1 MiB in every case. If every thread immediately uses the tool, deferral can make the first request slower. Directory and timing are consistent with Codex’s [catalog identity](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/codex-mcp/src/tool_catalog_cache.rs#L332-L353) and [startup decision](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/codex-mcp/src/connection_manager.rs#L834-L852). No claim about other providers or future versions.

## Can each helper be lighter?

[Earlier trials](../52614312149/26.04/resident/resident.jsonl) on a [different guest](../52614312149/26.04/resident/host.txt) tested one and twelve simultaneous starts, five balanced rounds, with 1,300 verified requests. The only change to the server code for the compiled arm was how the same file was loaded. Python checked the source before reusing its bytecode.

| Desktop tool start | 1 helper, MiB | 12 helpers, MiB | 12 sessions to first shell reply, ms | 12 sessions total, ms |
| --- | ---: | ---: | ---: | ---: |
| T3 OS | 7.8 | 84.9 | 1,446 | 3,099 |
| Isolated Python without site packages | 7.6 | 82.5 | 1,455 | 3,112 |
| Same, cached module import | 6.4 | 68.8 | 1,403 | 3,075 |
| Two client features off | 7.8 | 84.8 | 1,499 | 3,157 |

The active timers cover app and thread setup and four turns, excluding sampling delays and client teardown. A shell-only control ran four shell turns, so its total has a different operation mix. Its group PSS after the first turn was 165.9 MiB for twelve sessions. The compiled variant needs a different launcher. The [T3 OS doctor](https://github.com/pingdotgg/t3os/blob/v0.0.8/bin/t3os-doctor#L808-L815) checks the launch command. We left it and the shipped registration unchanged.

## Measurement boundary

[The harness](resident.py) registers the exact upstream server in a fresh client home. A local model endpoint drives shell reads with unique verified identifiers before and after a real desktop MCP `wait(0)` call. This exercises discovery, dispatch and replies without allocating displays. The tests exclude inference, GUI applications and T3 Code itself. A private cgroup contains each experiment. The driver sums proportional set size from `smaps_rollup`, excluding itself. Helper PSS is the subset matching the Python server. Small changes can reflect sharing with other processes.

Reproduce with the `resident` [workflow](https://github.com/imraghavojha/owndesk/blob/d17cb406e25630a034aa4921b1becb68b2fce74e/.github/workflows/ci.yml) or the `catalog` [workflow](https://github.com/imraghavojha/owndesk/blob/00d26cdc346b4a2ac8ad034602a70f341b90f1b4/.github/workflows/ci.yml) on fresh hosted machines. Each uses the upstream installation checks before measuring.

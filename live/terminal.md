# Live terminal tasks

[Thirty-two attempts](terminal.jsonl) used eight tasks from [Terminal-Bench 2](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6). Each task ran twice under each shell profile. This uses the upstream tasks and Python tests on a local runtime. It is a subset with environment changes, so the scores do not represent an official leaderboard run.

| Profile | Tasks | Checks | Elapsed s | CPU s | Tool calls | Shell executions | Output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T3 OS | 16/16 | 56/56 | 951.11 | 175.90 | 92 | 75 | 32,873 |
| OwnDesk | 14/16 | 54/56 | 1,048.52 | 84.13 | 95 | 83 | 38,633 |

No recorded shell command invoked the three extra tools. The comparison measures how the model worked with each set of instructions and available commands. Differences in model choices, service latency and cache state can dominate. The runtime and machine were shared.

| Task | T3 OS | OwnDesk | T3 OS s | OwnDesk s | T3 OS commands | OwnDesk commands |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [cancel-async-tasks](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/cancel-async-tasks) | 2/2 | 2/2 | 118.94 | 112.08 | 8 | 6 |
| [constraints-scheduling](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/constraints-scheduling) | 2/2 | 2/2 | 78.04 | 73.67 | 6 | 6 |
| [fix-git](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/fix-git) | 2/2 | 2/2 | 53.77 | 68.10 | 10 | 10 |
| [query-optimize](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/query-optimize) | 2/2 | 0/2 | 398.38 | 503.21 | 27 | 38 |
| [regex-log](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/regex-log) | 2/2 | 2/2 | 113.54 | 92.69 | 6 | 6 |
| [merge-diff-arc-agi-task](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/merge-diff-arc-agi-task) | 2/2 | 2/2 | 70.58 | 78.93 | 9 | 9 |
| [sqlite-db-truncate](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/sqlite-db-truncate) | 2/2 | 2/2 | 48.64 | 45.83 | 5 | 4 |
| [distribution-search](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/distribution-search) | 2/2 | 2/2 | 69.23 | 74.02 | 4 | 4 |

Both OwnDesk SQL submissions passed five checks, including correctness and runtime. The [task instructions](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/query-optimize/instruction.md) did not mention the [2,000-character cap](https://github.com/harbor-framework/terminal-bench-2/blob/2fd12b88aafdd04a52c298e3940bcb189f9766d6/query-optimize/tests/test_outputs.py#L233-L247). The grader counted 2,269 and 2,070 characters. We retain both failures. The SQL attempts also account for most of the CPU difference. For the other seven tasks the total times were 552.73 and 545.31 seconds, and CPU times were 37.73 and 38.72 seconds. This breakdown is descriptive only.

## Procedure

1. Start from the [pinned tasks](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6). Use the original environment files, including the Git history from the setup layer and the [read-only database](https://huggingface.co/datasets/pimpalgaonkar/terminalbench-sqlite-db/tree/84e42d43436afd2c21b4d3f94c05383fd3a6f78e) with SHA-256 `89eab7555b6b86a74b8e0ee5a7db7beec0b2575a45cd2b22fe132eae79f5ad5a`. Use fresh directories for each attempt. Verify all eight unmodified workspaces fail the full acceptance test.
2. Use Codex CLI 0.180.0 with GPT-6.3 Astra High. Use ephemeral workspace-write sessions with automatic review, user configuration ignored, memories and subagents off, no web search, and optional integrations off. Use the same [T3 OS manifest](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/etc/t3os/AGENTS.md) as developer instructions and the same [Bash hook](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/lib/t3os/agent-shell.sh), with shell snapshots off. For OwnDesk, append the [shell instructions](https://github.com/imraghavojha/owndesk/blob/6ea1e7e18d40a7f161b412e570e4f73c1c9144fd/AGENTS.md#shell-and-code) and prepend the three packaged commands to PATH. Both profiles use `OMP_NUM_THREADS=1` and `OPENBLAS_NUM_THREADS=1`.
3. Run the upstream task prompt with `/app` made relative to the initial working directory. Both profiles receive the same instructions to work locally, preserve the workspace boundary, avoid network access and external solutions, verify the result and respond briefly. Use the upstream agent timeout. Follow the sequence in the records. Reverse profile order for the second pair of every task.
4. Time the CLI from launch through exit. The fresh systemd scope supplies CPU and peak memory. Tool calls and commands are separate kinds of completed CLI events and can overlap. Token counts come from the final usage record. Fixtures and grading are timed separately. Host Python was 3.13.11 with NumPy 2.1.2, SciPy 1.15.3 and pytest 8.4.1.
5. Run the upstream tests against a copy under Bubblewrap with isolated networking, the original paths and read-only tests. Require all expected test cases with no errors or skips, a successful agent exit and unchanged protected inputs. Check the Git task separately for a new descendant commit on the required branch and exact file contents. No model output, private project content or account identifiers are included.

Use the per-attempt records for comparison. Two repetitions per task are too few to infer a general accuracy difference.

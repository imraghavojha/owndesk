# Exploratory live trials

The first four trials of [4f24f25](https://github.com/imraghavojha/owndesk/tree/4f24f251b37347441ce85ea70f715580fe2d35a3) are in [initial.jsonl](initial.jsonl). The model was GPT-6.3 Astra on high using Codex CLI 0.180.0, an ephemeral workspace-write session and automatic review. Each agent had the same prompt for its task, including a conditional suggestion to use the work tools when available. The T3 OS shell profile ran first on logs and second on the merge.

These are two local ports from [Terminal-Bench 2](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6). They use a different runtime from the official benchmark. [Log summary](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/log-summary-date-ranges) used the upstream deterministic generator. [Data merger](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/multi-source-data-merger) used the upstream data files. The current directory replaced `/app` and `./data` replaced `/data` in instructions. Python was 3.12 with pandas 2.2.3 and pyarrow 17.0.0. The unmodified upstream Python tests ran under pytest 8.4.1 in an isolated filesystem with the original output paths. Input hashes had to remain unchanged. Empty and incomplete submissions failed.

All four trials passed. The workspace tool lost both elapsed-time comparisons. It took 47.4 vs 31.2 seconds on logs and 50.9 vs 40.7 seconds on the merge. Action counts differed and time spent waiting for MCP calls includes approval overhead. The trial count is too small for a general ranking.

Wall time runs from client launch to exit, including inference. CPU is the cgroup delta. Peak memory is the whole scope's high-water mark, including fixture creation. Tool time sums may overlap. Ordinary executions and workspace tool calls are inside the outer tool calls, so their durations cannot be added together. Input tokens include cached tokens. Only trial summaries are published.

## Paired repository repairs

[repairs.jsonl](repairs.jsonl) contains 24 independent runs on six issues from [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a). Each issue ran twice per profile, alternating the starting profile by issue and reversing the order in round two. The names ending in 01 and 02 are the first pair. These are local experiments using a deliberately small selection of Python projects with working dependencies. They do not produce an official benchmark score.

Both sides used GPT-6.3 Astra high, Codex CLI 0.180.0, automatic review, an ephemeral workspace-write session with no memory or web search, installed dependencies and a separate clean checkout at the dataset's base commit. The prompt supplied the issue, asked for a minimal verified change and gave the test command form. The `t3os` arm added v0.0.8's shell hook and disabled shell snapshots. The `work` arm made [the workspace tools](https://github.com/imraghavojha/owndesk/tree/20221aec4964174dfc2f5d0d685b64739f951859/bin) available and appended guidance to group inspections, limit output, check edits promptly, run independent checks together, and choose the workspace server only if useful. **The prompt differed. No agent invoked an MCP tool during these repairs.** This tests a workflow and cannot isolate a runtime speedup.

The hidden verifier copied only the affected library directories to a fresh base checkout, applied the dataset's test patch and ran the relevant test modules in isolation. It checked the specified failing and previously passing tests. Agents never received reference solutions or the hidden patch. Before repairs, the six clean checkouts failed all nine target checks and passed all 352 prior checks. Each profile subsequently passed all 12 repairs, 18 target checks and 704 prior checks counting both rounds. This is a tie on accuracy.

| Issue | T3 OS hook, s | OwnDesk workflow, s | Hook calls | Workflow calls |
| --- | ---: | ---: | ---: | ---: |
| pallets__flask-5014 | 53.84 | 50.92 | 10 | 8 |
| pytest-dev__pytest-10051 | 64.10 | 46.90 | 12 | 7 |
| pytest-dev__pytest-10081 | 69.85 | 60.99 | 9 | 8 |
| django__django-16819 | 143.14 | 80.07 | 17 | 10 |
| django__django-16901 | 85.48 | 83.91 | 13 | 10 |
| pylint-dev__pylint-6528 | 209.90 | 235.11 | 26 | 23 |
| Total | 626.32 | 557.9 | 87 | 66 |

Times sum two runs per profile and issue. Wall time includes inference and the agent's own verification, excluding the separate hidden grader. Calls count outer tool requests. Overall, wall time fell 10.9%, total CPU fell from 98.24 s to 93.25 s, and uncached input tokens fell from 149,324 to 120,988. The mean scope peak rose from 137.1 to 167.1 MiB. The workflow was faster in 10 of 12 pairs, missed the 20% aggregate elapsed-time goal and was slower on Pylint overall. Model and host variability are substantial, especially with two trials per cell.

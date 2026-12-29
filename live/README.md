# Exploratory live trials

The first four trials of [4f24f25](https://github.com/imraghavojha/owndesk/tree/4f24f251b37347441ce85ea70f715580fe2d35a3) are in [initial.jsonl](initial.jsonl). The model was GPT-6.3 Astra on high using Codex CLI 0.180.0, an ephemeral workspace-write session and automatic review. Each agent had the same prompt for its task, including a conditional suggestion to use the work tools when available. The T3 OS shell profile ran first on logs and second on the merge.

These are two local ports from [Terminal-Bench 2](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6). They use a different runtime from the official benchmark. [Log summary](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/log-summary-date-ranges) used the upstream deterministic generator. [Data merger](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6/multi-source-data-merger) used the upstream data files. The current directory replaced `/app` and `./data` replaced `/data` in instructions. Python was 3.12 with pandas 2.2.3 and pyarrow 17.0.0. The unmodified upstream Python tests ran under pytest 8.4.1 in an isolated filesystem with the original output paths. Input hashes had to remain unchanged. Empty and incomplete submissions failed.

All four trials passed. The workspace tool lost both elapsed-time comparisons. It took 47.4 vs 31.2 seconds on logs and 50.9 vs 40.7 seconds on the merge. Action counts differed and time spent waiting for MCP calls includes approval overhead. The trial count is too small for a general ranking.

Wall time runs from client launch to exit, including inference. CPU is the cgroup delta. Peak memory is the whole scope's high-water mark, including fixture creation. Tool time sums may overlap. Ordinary executions and workspace tool calls are inside the outer tool calls, so their durations cannot be added together. Input tokens include cached tokens. Only trial summaries are published.

[Live terminal tasks](terminal.md) add 32 attempts across Git, SQLite, async programming, log processing and other terminal work. Both shell profiles used the T3 OS instructions. Failures count in the elapsed totals.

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

## Data tasks with no tool suggestion

[neutral.jsonl](neutral.jsonl) contains a new series with identical task prompts and no mention of the workspace tool. Each arm received each of the two public data tasks four times. Orders balance position for each task. The verifier and access mode were unchanged. The `t3os` arm kept the T3 OS shell profile and `shell` used stock shell settings. `lean` added the [short shell guidance](https://github.com/imraghavojha/owndesk/blob/f6167ca/AGENTS.md) and tools on PATH. `work` added the optional MCP server to that environment.

| Arm | Passed | Wall s | CPU s | Mean peak MiB | Outer tool calls | Uncached input | Output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| t3os | 8/8 | 269.35 | 19.39 | 95.6 | 25 | 37,985 | 9,179 |
| lean | 8/8 | 272.04 | 20.58 | 91.7 | 23 | 46,804 | 9,629 |
| work | 8/8 | 268.07 | 20.99 | 118.0 | 21 | 39,622 | 9,517 |
| shell | 8/8 | 292.59 | 19.28 | 101.8 | 26 | 45,120 | 9,818 |

All 32 runs passed and preserved the inputs. None of the agents called the workspace server. The difference between 268.07, 269.35 and 272.04 seconds over eight trials is too small for a speed claim. Keeping the optional server available raised measured memory use. A scripted replay in which the provider always chooses a new tool cannot predict whether a live agent will use it.

## Harder Python repairs

[32 more runs](holdout.jsonl) tested eight issues held out from the earlier trials with no tool suggestion in the task prompt. We used [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a) issues marked 1–4 hours or over four hours. Within each eligible project, sort by SHA-256 of `owndesk-holdout-1:` followed by the instance ID. Take the first five from Django 4.1 or newer and the first one each from pytest 7.2+, Pylint 3.0+ and Sphinx 7.0+. Project and version selection reflects locally available environments. The second round reversed both the issue order and the order within each pair.

Each attempt started with the same issue, a request for a minimal fix and focused tests, and the syntax for the local test runner. The agent could edit, run the tests and see the repository. It had no web search, prior memory, test patch or reference solution. The T3 OS arm used the v0.0.8 shell hook, disabled snapshots and the applicable [headless and resource guidance](https://github.com/pingdotgg/t3os/blob/d40d76f0d684dceb67251a382da00bfffab57d78/stick/root/etc/t3os/AGENTS.md). The other arm used the regular Codex shell, tools on PATH and [OwnDesk shell guidance](https://github.com/imraghavojha/owndesk/blob/63cef9275bf9ec85d11df922ff8bb621abb73b96/AGENTS.md#shell-and-code). Both used GPT-6.3 Astra high and the same CLI, automatic review and workspace-write settings as above. The profiles differed in shell configuration, tools on PATH and agent guidance. They shared the same Linux host.

The separate grader used Python 3.11.14 and a clean checkout per attempt with only product sources copied over. It ran the hidden test patch under filesystem isolation. Full test IDs from the baseline disambiguated parameterized tests in the non-Django suites, including cases with spaces in their names. The eight unmodified checkouts had 16 failing and 808 passing checks. One of the 17 target checks was already passing locally. A repair had to preserve all prior checks and pass every target for that issue (17 targets and 807 prior checks across the set). It also required a zero test-runner status, a tracked patch and successful client exit. Each issue counted once per attempt, regardless of its test count.

| Issue | T3 OS solved | T3 OS s | OwnDesk solved | OwnDesk s |
| --- | ---: | ---: | ---: | ---: |
| django__django-15503 | 2/2 | 108.55 | 2/2 | 95.59 |
| django__django-15629 | 2/2 | 514.54 | 2/2 | 414.63 |
| django__django-15268 | 2/2 | 85.00 | 2/2 | 91.91 |
| django__django-15957 | 2/2 | 267.12 | 2/2 | 243.88 |
| django__django-15128 | 2/2 | 172.41 | 2/2 | 204.50 |
| pytest-dev__pytest-10356 | 0/2 | 108.13 | 0/2 | 150.47 |
| pylint-dev__pylint-8898 | 0/2 | 166.11 | 1/2 | 162.07 |
| sphinx-doc__sphinx-11510 | 0/2 | 300.69 | 0/2 | 224.03 |
| Total | 10/16 | 1,722.55 | 11/16 | 1,587.07 |

| Profile | Target checks | Prior checks | CPU s | Mean peak MiB | Tool calls | Tool s | Uncached input | Output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T3 OS | 28/34 | 1,614/1,614 | 229.82 | 187.3 | 196 | 196.73 | 397,274 | 51,767 |
| OwnDesk | 29/34 | 1,614/1,614 | 223.29 | 183.3 | 182 | 183.81 | 368,807 | 50,561 |

OwnDesk used 7.9% less time overall. It was faster in 9/16 pairs and 6/10 where both solved the issue. Including unsuccessful attempts, time per accepted repair was 172.26 s for T3 OS and 144.28 s for OwnDesk. Only one pair differed in success. Both profiles failed both attempts on pytest and Sphinx. The sum of outer tool durations was about 11–12% of wall time. The remainder includes inference, transport, approvals outside the measured actions and client overhead. These observations do not isolate a causal effect of the shell or show a dependable accuracy improvement.

## Live C++ and TypeScript repairs

[The 48 attempts](multilingual.jsonl) used GPT-6.3 Astra High with Codex 0.180.0 on one Linux host. Each of eight issues had two attempts per profile. The second pass reversed the issue sequence. No model saw another attempt, the test patch or the reference solution. This is a local port of [SWE-bench Multilingual](https://huggingface.co/datasets/SWE-bench/SWE-bench_Multilingual/tree/846e647b9f33c0b51b739d005d13d85493c9af09). These are earlier shell profiles. They do not compare two installed operating systems.

| Profile | Solved | C++ s | TypeScript s | Total s | CPU s | Tool calls | Uncached input | Output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T3 OS shell | 12/16 | 1,103.91 | 438.36 | 1,542.26 | 1,179.51 | 172 | 278,673 | 31,044 |
| OwnDesk shell | 12/16 | 1,396.75 | 481.17 | 1,877.92 | 1,594.97 | 190 | 280,740 | 35,619 |
| OwnDesk with reproduction guidance | 12/16 | 1,171.44 | 495.73 | 1,667.17 | 1,387.85 | 177 | 276,561 | 33,553 |

Each profile passed 50 of 54 target checks and all 1,260 prior checks. The two OwnDesk profiles were faster in only four pairs each. One unsuccessful C++ attempt on fmt 3863 accounted for 221.24 s of the 335.66 s gap between the first two profiles. Among the same 12 successful attempts, the totals were 1,117.24 s, 1,161.87 s and 1,193.43 s. The sample is small and the model chose different actions each time.

### Method

- For each of fmt and Vue, take cases from 2022 onward with a nonempty failing test list and at least ten prior checks. Sort by SHA-256 of the UTF-8 string `owndesk-multi-1:` followed by the instance ID. Take the first four. The selected fmt issues were 3863, 3272, 3750 and 3901. The Vue issues were 11915, 11739, 11589 and 11899.
- Use clean repositories at the dataset's base commits. Before agent runs, apply the dataset test patch, run the affected test file and freeze every observed passing and failing test name. This included one whitespace difference in a Vue test name and additional Vue assertions that the dataset list omitted. For 11915 we also verified that the unpatched file was green. Each pass required all 27 initially failing and 630 initially passing checks across the eight cases.
- Run each agent in a separate writable workspace, using automatic approval review, no web search, memory or subagents and a fresh systemd scope. Each got the original issue, an instruction to fix and verify it with focused tests and the same command forms. The T3 profile used the [upstream Bash hook](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/lib/t3os/agent-shell.sh), shell snapshots off and the headless and resource advice from its guide. The OwnDesk profiles had a short shell guide, grouping and checking advice and the capacity and check tools on PATH. The third added a request to reproduce the bug with a small test and then run it with the surrounding suite. Project notes varied by profile. Host instructions were common.
- Grade a fresh checkout with only the resulting production source directories copied across. Apply the held-out test patch, rebuild with CMake 3.31.6, Ninja 1.11.1 and GCC 13.3.0 or use offline pnpm 9.10.0, Node 22.23.5 and the project's Vitest. Grading runs inside Bubblewrap. Require a tracked change, successful client and runner exits, all named outcomes and no additional failures. Setup and external grading are recorded separately from live session wall and CPU time.
- For the last 45 trials we recorded relative event timestamps and merged overlapping tool intervals. Total occupied tool time over those 15 cases per profile was 448.13 s, 661.76 s and 556.59 s in table order. Commands matching compiler, CMake build, Make or Ninja invocation patterns occupied 341.91 s, 528.90 s and 423.04 s within those intervals. A compound command can also include other work. These durations are estimates of time occupied by commands, not standalone compiler profiles. The first triplet has only sums of individual calls.

### Two misses shared by all profiles

- For fmt 3863 the grader expected quotes in a plain range-string rendering. A separate C++ check for the plain and debug forms with an embedded tab failed on the original and passed both assertions for all six attempts. See [range formatter wording](https://eel.is/c++draft/format.range.formatter).
- For Vue 11899 the exact output check disagreed on the position of a comment. We separately tested scoped background declarations in a nested media rule and a second example containing a comment and sibling selectors. Both probes failed on the original and passed for all six attempts. This did not test every aspect of the generated CSS.

These secondary checks came after inspection of the misses. They have no effect on the strict scores. Rows include counts and timings only. No private prompts, tool outputs or model patches are included.

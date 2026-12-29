# Agent execution benchmarks

Measure what the environment spends on a fixed sequence of requests. A local HTTP server supplies scripted tool calls to real Codex clients. This keeps inference, network time and model choices out of the measurement. The results cover the specified tool paths on one Linux installation. They cannot establish a whole-OS ranking or the success rate of an autonomous agent.

[Published measurements](https://github.com/imraghavojha/owndesk/tree/evidence/agent-work) include per-call timings, checksums and live task summaries. The workspace tools missed the full-access coding target on one hosted runner and lost the first two live data tasks.

## Parallel worktrees

Keep worktrees and package caches on the same filesystem so package managers can link files. Give each agent its own writable checkout. Leave Git's worker count unset unless you measure a benefit for your workload. In [756 verified checkouts](https://github.com/imraghavojha/owndesk/tree/efb49f2bb55ce65401e315f23ca45f15d58d45fe/checkout), automatic workers helped a single checkout and slowed four simultaneous checkouts on both four-CPU hosts.

For repeated installs in mutually trusted pnpm 12 worktrees, try the [experimental global virtual store](https://pnpm.io/global-virtual-store) on a fresh checkout. This example assumes the packages are cached and the project can skip install scripts.

```sh
pnpm --config.virtual-store-type=global install --offline --frozen-lockfile --ignore-scripts
```

Run the project's normal checks. Dependencies are shared writable files, and some tools expect a local module layout. [T3 Code and Vue trials](https://github.com/imraghavojha/owndesk/tree/efb49f2bb55ce65401e315f23ca45f15d58d45fe/dependencies) used more disk on the first install and 85–87% less additional space on repeat installs. Concurrent Vue tests failed once with each store. Serial verification passed on another worker.

Group related reads in the regular shell. [Matched replays](https://github.com/imraghavojha/owndesk/tree/fb684319c13e589183dd2144c4ba000a21d1a950/shared) found most of the improvement came from fewer requests. [Four test suites](https://github.com/imraghavojha/owndesk/tree/34cda4bd5ffe72eee031b09c03691ab4c3f35e8b/checks) already ran concurrently through native Codex calls. Use `agent-check` when you want less output or a lower worker limit.

## Reproduce a run

Use Linux with cgroup v2, a working Codex sandbox, Bash, Git, Python 3.10+, ripgrep and zstd. The CI job uses Codex CLI 0.180.0. Checkout and inspect the pinned T3 OS source before running. The benchmark checks the shell hook's SHA-256 before executing it.

```bash
git clone --depth 1 --branch v0.0.8 https://github.com/pingdotgg/t3os.git /path/to/t3os
systemd-run --user --scope --quiet -- python3 -B bench/agents/replay.py \
  --task coding --t3os /path/to/t3os --agents 1 > coding.jsonl
systemd-run --user --scope --quiet -- python3 -B bench/agents/replay.py \
  --task analysis --t3os /path/to/t3os --agents 4 > analysis.jsonl
python3 bench/agents/score.py coding.jsonl analysis.jsonl
```

Choose 1, 2 or 4 clients. Six rounds balance order across all permutations. Use a new `--seed` range for additional runs. CI's manual `agents` suite runs each combination on Ubuntu 24.04 and 26.04. Keep each host's results separate.

**Access modes.** The local commands above use a sandbox. CI repeats the same workloads on disposable runners with `--full-access`, which removes per-command sandboxing and launches the MCP server directly. Use that comparison only in a disposable environment without credentials. This matches the [T3 Code full-access mode](https://github.com/pingdotgg/t3code/blob/5a750d1a8cbf7911424c0d3515eadaba4a784d44/apps/server/src/provider/CodexProvider.ts) for the client. Scoring keeps the modes separate.

## What runs

- **Coding** starts from a disposable Git commit, inspects files, searches source and history, reproduces a test failure, edits the source, checks the diff, compiles, reruns tests and checks the worktree. The driver also reads the resulting source. The default sandbox allows workspace writes.
- **Analysis** reads seeded JSONL and SQLite data. The default sandbox is read-only. Every arm runs the same snippets, reopening its inputs each time. The driver computes the answers when it generates the rows and checks that write access matches the requested mode.

Each client gets an isolated home, a clean environment and its own working directory. No API key, user configuration or desktop is required. The server sends only the code from [workloads.py](workloads.py). The local MCP approval setting is for this fixed test alone.

The `t3os` arm uses the [v0.0.8 Codex shell settings](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/sbin/t3os-desktop-setup#L49-L52) and upstream Bash hook. The `shell` arm uses Codex defaults, which OwnDesk leaves in place. The `work` arm uses one [agent-work](../../bin/agent-work) sandbox per session with the same access mode, fresh Bash processes for coding and a persistent Python interpreter for analysis. All three run headless.

## Reading the output

The first untimed client initializes each profile's Codex home without executing tools. Each measured session starts a new process. Add `--fresh` to include first-use database creation every time.

- **Call** runs from dispatch of the fixed request to arrival of the next model request. It includes client processing, sandbox and tool overhead. Startup runs from launch to first request.
- **Wall** runs from the first client launch through the last client exit in a cohort. **CPU** uses the dedicated cgroup's `cpu.stat` delta, including the harness and sandbox descendants. Both exclude fixture creation.
- **Speedup** is the median of T3 OS wall time divided by the other arm's wall time for the same seed and concurrency. Other fields show medians and nearest-rank p95s in milliseconds. With six cohorts the wall p95 is just the maximum.
- Any wrong output fails the run. Scoring rejects incomplete sessions, duplicate seeds and unmatched arms. Save the raw JSONL as well as the summary.

## Repository scans

The manual `repositories` suite checks Git on OwnDesk, Django and T3 Code. Use a recent Linux Git with built-in [file monitor support](https://git-scm.com/docs/git-fsmonitor--daemon) on a local filesystem. The runner needs space for three disposable clones. It changes no source repository settings.

```sh
python3 -B bench/agents/repositories.py /path/to/checkout > repo.jsonl
```

Each clone uses a normal index. Stock Git, the native monitor alone, and the monitor plus the untracked-file cache see the same edits, renames, newly populated directories and restorations. Status runs first and may refresh the index. Diff statistics and a status read with optional locks disabled measure subsequent warm reads. All three commands must agree byte for byte across clones at each step. Only a completed file ending in `verified` counts.

The report separates observed monitor readiness (`ready_ms`, including status probes), daemon CPU time, proportional memory and watch count from the individual commands. Include those costs when comparing short sessions and parallel worktrees.

## Experimental workspace server

Try this for repeated short operations in one workspace. Keep using built-in commands when starting another tool would require a separate approval for every call. The scripted replay measures preapproved fixture commands. The [live trials](https://github.com/imraghavojha/owndesk/tree/evidence/agent-work/live) include the cost of approval and agent decisions.

`bin/agent-work` serves two MCP tools over stdio. `shell` starts a fresh noninteractive Bash for each call and returns the exit code and combined output. `python` keeps imports and variables for repeated analysis. Use a fresh process when testing a module you just changed.

To try it in one Codex session, put this checkout's `bin` on your PATH and launch Codex from the working directory. This example runs the tools in a separate read-only sandbox for that session.

```sh
export PATH="$PWD/bin:$PATH"
codex --disable mcp_connection_sharing \
  -c 'mcp_servers.work={command="codex",args=["sandbox","-c","sandbox_mode=\"read-only\"","--","agent-work"]}'
```

For edits in a trusted working directory, replace `read-only` with `workspace-write`. The server runs with its own launch permissions throughout the session. Use one process per agent and workspace. It requires Linux, Python 3 and Bash. Both tools have no interactive stdin, cap output at about 32 KiB and time out after 60 seconds. Use the regular terminal for long jobs, full logs or interactive programs. Disconnecting discards interpreter state.

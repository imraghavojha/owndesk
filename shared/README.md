# Shared Codex app server

A single app server owns one, two or four concurrent threads. Each uses its own generated workspace and a local deterministic model. Every thread completes three turns of four tool calls in a fixed sequence. No real inference, remote service or model decisions are included. These measurements isolate a shared execution path used in agent development. They do not include the T3 Code UI, real model time, a T3 OS installation or the desktop.

## Reproduce

Use a disposable Linux VM or CI runner without credentials. The [workflow](../.github/workflows/ci.yml) installs Codex CLI 0.180.0 and checks out both revisions. Select `shared` to replay the schedules in the raw files. To inspect a single sandboxed cohort, apply the ID offset patch to a **disposable** checkout of [the harness](https://github.com/imraghavojha/owndesk/tree/e2beecab4028a767a55c68f8eeecdc3fac4b303e/bench/agents). The patch keeps call IDs unique across turns. Run from that checkout with `evidence` set to the absolute path of this evidence branch.

```sh
git apply "$evidence/shared/replay.patch"
export T3=/path/to/t3os-v0.0.8
systemd-run --user --scope --quiet -- python3 -B "$evidence/shared/trial.py" shell coding 2 --seed 400
```

The `t3os` arm uses the T3 OS Codex hook and shell snapshot setting. `shell` keeps stock Codex defaults. `nonlogin` disables login shells for comparison, which can skip a user's profile. `work` uses a dedicated preapproved server per workspace for these fixed operations. The sandboxed runs launch each server in its own matching Codex sandbox. Full access removes that sandbox for all arms. Use full access only in a disposable environment.

## Local VM

Ubuntu 26.04, Linux 7.0.0-48-generic, two virtual CPUs, 2,651,544 KiB guest memory, Python 3.14.4, Git 2.53.0 and ext4. The physical host also ran the orchestration session. Four balanced orders per cell. All 5,376 scripted calls passed, including final coding tree checks. No failures were filtered. The sandboxed run resumed at row 85 after the SSH connection closed.

Values marked × are median ratios of T3 OS configuration time to candidate time matched by task, mode, seed and concurrency. Larger is faster. Turn time includes all three turns after threads open. Open includes opening threads. Cold includes launching the app server through completion of the last turn. CPU includes shutdown. Memory is cgroup anonymous memory after the final turn in MiB, shown as T3 setting / workspace tool. Cold server initialization varied widely. Four observations are too few to establish small differences.

### [Full access](fullcold.jsonl)

| Task | Threads | T3 turns ms | Shell turns | Nonlogin turns | Work turns | Work with open | Work cold | Work CPU | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 1 | 1432.5 | 1.56× | 1.77× | 2.34× | 1.90× | 0.95× | 1.71× | 35.0 / 42.1 |
| coding | 2 | 2653.9 | 1.77× | 1.92× | 2.53× | 2.05× | 2.09× | 2.01× | 39.7 / 54.3 |
| coding | 4 | 3974.1 | 1.36× | 1.54× | 1.77× | 1.43× | 1.85× | 1.46× | 49.8 / 80.2 |
| analysis | 1 | 1509.8 | 1.29× | 1.41× | 4.57× | 3.36× | 2.63× | 2.42× | 35.9 / 47.3 |
| analysis | 2 | 2255.8 | 1.37× | 1.65× | 4.39× | 3.01× | 2.43× | 2.78× | 40.5 / 63.5 |
| analysis | 4 | 4912.6 | 1.36× | 1.26× | 2.83× | 2.13× | 1.97× | 2.08× | 50.8 / 96.3 |

### [Sandboxed](sandboxcold.jsonl)

| Task | Threads | T3 turns ms | Shell turns | Nonlogin turns | Work turns | Work with open | Work cold | Work CPU | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 1 | 2138.8 | 1.39× | 1.47× | 3.23× | 2.45× | 3.29× | 1.99× | 35.2 / 61.5 |
| coding | 2 | 3178.3 | 1.19× | 1.71× | 3.10× | 2.16× | 1.54× | 1.96× | 40.4 / 93.0 |
| coding | 4 | 4172.3 | 1.01× | 1.08× | 1.83× | 1.34× | 1.55× | 1.29× | 50.0 / 155.9 |
| analysis | 1 | 2213.5 | 1.36× | 1.38× | 5.38× | 3.37× | 2.82× | 2.44× | 36.1 / 61.7 |
| analysis | 2 | 3043.3 | 1.25× | 1.33× | 4.38× | 2.53× | 1.98× | 2.21× | 41.1 / 91.8 |
| analysis | 4 | 5957.8 | 1.24× | 1.06× | 6.59× | 4.02× | 3.50× | 3.76× | 51.6 / 153.3 |

The default shell saves most setup, with less consistent gains under sandboxed parallel load. The workspace server benefits repeated analysis and adds per-thread memory. Starting the server for a single short coding session can lose time. Keep it optional.

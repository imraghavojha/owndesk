# Shared Codex app server

A single app server owns one, two or four concurrent threads. Each uses its own generated workspace and a local deterministic model. Every thread completes three turns of four tool calls in a fixed sequence. No real inference, remote service or model decisions are included. These measurements isolate a shared execution path used in agent development. They do not include the T3 Code UI, real model time, a T3 OS installation or the desktop.

## Reproduce

Use a disposable Linux VM or CI runner without credentials. The [workflow](../.github/workflows/ci.yml) installs Codex CLI 0.180.0 and checks out both revisions. Select `shared` to replay the schedules in the raw files. To inspect a single sandboxed cohort, apply the ID offset patch to a **disposable** checkout of [the harness](https://github.com/imraghavojha/owndesk/tree/e2beecab4028a767a55c68f8eeecdc3fac4b303e/bench/agents). The patch keeps call IDs unique across turns and checks each expected result separately in grouped calls. Run from that checkout with `evidence` set to the absolute path of this evidence branch.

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
| coding | 1 | 1432.5 | 1.565× | 1.767× | 2.338× | 1.902× | 0.954× | 1.710× | 35.0 / 42.1 |
| coding | 2 | 2653.9 | 1.767× | 1.922× | 2.534× | 2.049× | 2.086× | 2.014× | 39.7 / 54.3 |
| coding | 4 | 3974.1 | 1.358× | 1.542× | 1.774× | 1.432× | 1.851× | 1.459× | 49.8 / 80.2 |
| analysis | 1 | 1509.8 | 1.286× | 1.406× | 4.574× | 3.358× | 2.626× | 2.416× | 35.9 / 47.3 |
| analysis | 2 | 2255.8 | 1.372× | 1.649× | 4.391× | 3.008× | 2.431× | 2.776× | 40.5 / 63.5 |
| analysis | 4 | 4912.6 | 1.357× | 1.256× | 2.832× | 2.130× | 1.973× | 2.079× | 50.8 / 96.3 |

### [Sandboxed](sandboxcold.jsonl)

| Task | Threads | T3 turns ms | Shell turns | Nonlogin turns | Work turns | Work with open | Work cold | Work CPU | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 1 | 2138.8 | 1.389× | 1.465× | 3.234× | 2.449× | 3.287× | 1.988× | 35.2 / 61.5 |
| coding | 2 | 3178.3 | 1.188× | 1.708× | 3.096× | 2.162× | 1.537× | 1.960× | 40.4 / 93.0 |
| coding | 4 | 4172.3 | 1.010× | 1.084× | 1.835× | 1.337× | 1.554× | 1.286× | 50.0 / 155.9 |
| analysis | 1 | 2213.5 | 1.364× | 1.375× | 5.378× | 3.370× | 2.816× | 2.437× | 36.1 / 61.7 |
| analysis | 2 | 3043.3 | 1.252× | 1.329× | 4.385× | 2.526× | 1.980× | 2.205× | 41.1 / 91.8 |
| analysis | 4 | 5957.8 | 1.242× | 1.056× | 6.589× | 4.017× | 3.499× | 3.762× | 51.6 / 153.3 |

The default shell saves most setup, with less consistent gains under sandboxed parallel load. The workspace server benefits repeated analysis and adds per-thread memory. Starting the server for a single short coding session can lose time. Keep it optional.

## Hosted replication

[Run 52560168432](https://github.com/imraghavojha/owndesk/actions/runs/52560168432) repeated the same 192 cohorts on each of two four-vCPU Ubuntu workers. All 10,752 calls passed. The counts, seeds, order and expected outputs were checked. The guest and these workers differ substantially in CPU, runtime and filesystem. These are within-worker speedups. The full-access Ubuntu 24.04 cold coding results are close to the 1.2× threshold and include misses at two and four threads. The CPU results also include misses. The workspace tool uses additional anonymous memory throughout.

[Ubuntu 24.04 worker details](../52560168432/24.04/host.txt)

### [24.04 full access](../52560168432/24.04/fullcold.jsonl)

| Task | Threads | T3 turns ms | Shell turns | Nonlogin turns | Work turns | Work with open | Work cold | Work CPU | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 1 | 463.3 | 1.085× | 1.217× | 1.475× | 1.312× | 1.225× | 1.177× | 36.1 / 41.4 |
| coding | 2 | 526.6 | 1.070× | 1.177× | 1.444× | 1.267× | 1.195× | 1.186× | 41.8 / 52.6 |
| coding | 4 | 827.1 | 1.084× | 1.230× | 1.433× | 1.234× | 1.196× | 1.218× | 53.1 / 74.8 |
| analysis | 1 | 659.5 | 1.060× | 1.141× | 3.500× | 2.828× | 2.122× | 1.922× | 36.5 / 46.9 |
| analysis | 2 | 720.7 | 1.062× | 1.154× | 2.908× | 2.357× | 1.895× | 1.948× | 42.2 / 62.8 |
| analysis | 4 | 1104.8 | 1.061× | 1.143× | 2.630× | 2.136× | 1.866× | 2.210× | 53.8 / 95.0 |

### [24.04 sandboxed](../52560168432/24.04/sandboxcold.jsonl)

| Task | Threads | T3 turns ms | Shell turns | Nonlogin turns | Work turns | Work with open | Work cold | Work CPU | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 1 | 840.8 | 1.037× | 1.090× | 2.572× | 1.854× | 1.635× | 1.473× | 35.9 / 60.6 |
| coding | 2 | 964.8 | 1.046× | 1.117× | 2.529× | 1.805× | 1.626× | 1.528× | 41.6 / 91.0 |
| coding | 4 | 1469.7 | 1.039× | 1.115× | 2.496× | 1.780× | 1.653× | 1.605× | 53.0 / 150.9 |
| analysis | 1 | 959.8 | 1.025× | 1.083× | 4.945× | 3.040× | 2.365× | 2.074× | 36.9 / 61.1 |
| analysis | 2 | 1064.1 | 1.041× | 1.097× | 4.168× | 2.638× | 2.178× | 2.129× | 42.5 / 91.7 |
| analysis | 4 | 1600.6 | 1.035× | 1.105× | 3.831× | 2.458× | 2.175× | 2.402× | 54.1 / 151.1 |

[Ubuntu 26.04 worker details](../52560168432/26.04/host.txt)

### [26.04 full access](../52560168432/26.04/fullcold.jsonl)

| Task | Threads | T3 turns ms | Shell turns | Nonlogin turns | Work turns | Work with open | Work cold | Work CPU | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 1 | 707.6 | 1.443× | 1.551× | 1.923× | 1.659× | 1.474× | 1.477× | 37.6 / 45.5 |
| coding | 2 | 781.6 | 1.363× | 1.537× | 1.743× | 1.442× | 1.335× | 1.388× | 43.3 / 58.6 |
| coding | 4 | 1346.8 | 1.388× | 1.523× | 1.908× | 1.542× | 1.444× | 1.499× | 53.5 / 83.9 |
| analysis | 1 | 855.3 | 1.404× | 1.444× | 4.347× | 3.276× | 2.328× | 2.171× | 38.5 / 50.0 |
| analysis | 2 | 970.3 | 1.260× | 1.368× | 3.378× | 2.535× | 2.007× | 2.108× | 43.8 / 67.0 |
| analysis | 4 | 1459.1 | 1.387× | 1.463× | 3.217× | 2.392× | 2.063× | 2.434× | 55.0 / 101.7 |

### [26.04 sandboxed](../52560168432/26.04/sandboxcold.jsonl)

| Task | Threads | T3 turns ms | Shell turns | Nonlogin turns | Work turns | Work with open | Work cold | Work CPU | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 1 | 1042.9 | 1.147× | 1.230× | 2.982× | 2.098× | 1.793× | 1.700× | 37.8 / 64.4 |
| coding | 2 | 1330.1 | 1.183× | 1.272× | 2.855× | 2.019× | 1.809× | 1.790× | 43.1 / 96.5 |
| coding | 4 | 2104.4 | 1.232× | 1.333× | 2.990× | 1.982× | 1.829× | 1.812× | 53.8 / 160.3 |
| analysis | 1 | 1066.8 | 1.146× | 1.194× | 5.720× | 3.183× | 2.446× | 2.202× | 38.5 / 63.7 |
| analysis | 2 | 1369.5 | 1.165× | 1.284× | 4.650× | 2.763× | 2.277× | 2.289× | 43.4 / 95.4 |
| analysis | 4 | 2165.3 | 1.227× | 1.291× | 4.874× | 2.539× | 2.230× | 2.415× | 54.5 / 157.3 |

## Groups of related operations

The separate `groups` job compares `t3os`, `shell`, and `work`, each with four individual requests per turn and with a single request grouping those same operations. Both choices exercise all twelve original steps in three turns. The shell stops at the first unexpected exit. Python reopens inputs each time as before. An explicit separator lets the verifier check each output independently. [Six balanced orders](schedule.py) rotate all six choices for each workload and thread count. Comparing grouped and ungrouped requests measures the effect of changing the workflow. Comparing the two grouped shell arms isolates the effect of the configuration for that workflow.

[Run 52561996059](https://github.com/imraghavojha/owndesk/actions/runs/52561996059) verified 24,192 operations in 15,120 tool requests over 864 cohorts. With separate calls as the T3 control, grouped stock shell turned in apparent speedups from 1.495× to 3.142×. **Giving the T3 shell the same grouping reduced those ratios to 1.002× through 1.127×.** Agents on either system can use this technique. The guided workflow cannot take credit for a platform-level difference.

Here the first ratio compares grouped stock shell turns with **ungrouped** T3 turns. Every subsequent ratio uses **grouped** T3 as the control, and all candidates are grouped. Turn time starts after the threads open. Cold includes the server launch and thread opening. Memory is MiB at the last turn for grouped T3 / stock shell / work. See [24.04 details](../52561996059/24.04/host.txt) and [26.04 details](../52561996059/26.04/host.txt).

| Host | Task | Threads | Shell vs separate | Shell turns | Shell cold | Work turns | Work cold | Work CPU | Memory |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [24.04 full](../52561996059/24.04/fullcold.jsonl) | coding | 1 | 1.618× | 1.009× | 0.993× | 1.173× | 1.015× | 0.963× | 34.5 / 35.0 / 39.9 |
| [24.04 full](../52561996059/24.04/fullcold.jsonl) | coding | 2 | 1.558× | 1.008× | 1.002× | 1.179× | 1.007× | 0.947× | 39.6 / 40.4 / 51.0 |
| [24.04 full](../52561996059/24.04/fullcold.jsonl) | coding | 4 | 1.495× | 1.008× | 0.991× | 1.139× | 0.970× | 0.948× | 47.3 / 48.2 / 70.5 |
| [24.04 full](../52561996059/24.04/fullcold.jsonl) | analysis | 1 | 2.495× | 1.024× | 1.014× | 2.041× | 1.322× | 1.195× | 35.1 / 35.4 / 45.1 |
| [24.04 full](../52561996059/24.04/fullcold.jsonl) | analysis | 2 | 2.328× | 1.007× | 1.001× | 1.786× | 1.236× | 1.174× | 39.7 / 40.8 / 60.0 |
| [24.04 full](../52561996059/24.04/fullcold.jsonl) | analysis | 4 | 2.108× | 1.016× | 0.996× | 1.586× | 1.186× | 1.236× | 47.6 / 48.9 / 87.9 |
| [24.04 sandbox](../52561996059/24.04/sandboxcold.jsonl) | coding | 1 | 2.160× | 1.010× | 1.005× | 1.529× | 1.029× | 0.942× | 34.6 / 34.8 / 59.0 |
| [24.04 sandbox](../52561996059/24.04/sandboxcold.jsonl) | coding | 2 | 2.137× | 1.002× | 0.998× | 1.518× | 1.011× | 0.919× | 39.3 / 40.3 / 88.9 |
| [24.04 sandbox](../52561996059/24.04/sandboxcold.jsonl) | coding | 4 | 2.002× | 1.010× | 0.994× | 1.461× | 0.992× | 0.948× | 48.3 / 49.5 / 146.1 |
| [24.04 sandbox](../52561996059/24.04/sandboxcold.jsonl) | analysis | 1 | 2.811× | 1.021× | 1.015× | 2.582× | 1.240× | 1.103× | 34.9 / 35.5 / 59.4 |
| [24.04 sandbox](../52561996059/24.04/sandboxcold.jsonl) | analysis | 2 | 2.724× | 1.006× | 0.995× | 2.189× | 1.166× | 1.052× | 39.6 / 40.6 / 88.6 |
| [24.04 sandbox](../52561996059/24.04/sandboxcold.jsonl) | analysis | 4 | 2.457× | 1.009× | 0.996× | 1.937× | 1.145× | 1.122× | 46.9 / 48.0 / 145.7 |
| [26.04 full](../52561996059/26.04/fullcold.jsonl) | coding | 1 | 1.870× | 1.078× | 1.030× | 1.277× | 1.065× | 0.992× | 36.2 / 37.0 / 43.6 |
| [26.04 full](../52561996059/26.04/fullcold.jsonl) | coding | 2 | 1.911× | 1.086× | 1.058× | 1.304× | 1.032× | 0.968× | 41.0 / 42.0 / 56.3 |
| [26.04 full](../52561996059/26.04/fullcold.jsonl) | coding | 4 | 1.883× | 1.114× | 1.041× | 1.315× | 0.996× | 0.992× | 49.4 / 49.5 / 79.6 |
| [26.04 full](../52561996059/26.04/fullcold.jsonl) | analysis | 1 | 2.880× | 1.127× | 1.056× | 2.259× | 1.265× | 1.175× | 36.8 / 37.4 / 48.4 |
| [26.04 full](../52561996059/26.04/fullcold.jsonl) | analysis | 2 | 2.794× | 1.108× | 1.063× | 2.019× | 1.201× | 1.143× | 41.9 / 42.4 / 65.3 |
| [26.04 full](../52561996059/26.04/fullcold.jsonl) | analysis | 4 | 2.515× | 1.080× | 1.049× | 1.819× | 1.184× | 1.209× | 49.2 / 50.6 / 95.6 |
| [26.04 sandbox](../52561996059/26.04/sandboxcold.jsonl) | coding | 1 | 2.405× | 1.073× | 0.990× | 1.597× | 0.987× | 0.953× | 36.3 / 37.0 / 63.0 |
| [26.04 sandbox](../52561996059/26.04/sandboxcold.jsonl) | coding | 2 | 2.364× | 1.056× | 1.022× | 1.612× | 1.054× | 0.947× | 41.0 / 42.0 / 94.7 |
| [26.04 sandbox](../52561996059/26.04/sandboxcold.jsonl) | coding | 4 | 2.289× | 1.061× | 1.033× | 1.609× | 1.003× | 0.963× | 49.6 / 51.0 / 155.3 |
| [26.04 sandbox](../52561996059/26.04/sandboxcold.jsonl) | analysis | 1 | 3.142× | 1.089× | 0.975× | 2.812× | 1.248× | 1.062× | 37.1 / 37.5 / 62.7 |
| [26.04 sandbox](../52561996059/26.04/sandboxcold.jsonl) | analysis | 2 | 3.091× | 1.091× | 1.036× | 2.489× | 1.145× | 1.041× | 41.6 / 42.5 / 93.2 |
| [26.04 sandbox](../52561996059/26.04/sandboxcold.jsonl) | analysis | 4 | 2.798× | 1.098× | 1.054× | 2.228× | 1.137× | 1.095× | 48.9 / 49.9 / 152.8 |

With matched groups, the optional server cleared 1.2× on active analysis turns in all twelve cases. It cleared that mark in six analysis cases and no coding cases when starting cold. It used more memory at every setting. The stock shell remains the default.

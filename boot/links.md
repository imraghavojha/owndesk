# Reusing a connection to a private worker

[The worker launcher](https://github.com/imraghavojha/owndesk/blob/2cfcac53b29bf66a6645532806e56cb98d6ef819/tools/worker.sh) lets each ordinary SSH call open a fresh shell over an existing connection. Run the client from that worker's private directory. OpenSSH closes an idle master after 60 seconds. Use `ssh -S none -F ssh.conf worker` to force a new connection or `ssh -F ssh.conf -O exit worker` to close the master.

## A complete repair over SSH

[Run 52661608458](https://github.com/imraghavojha/owndesk/actions/runs/52661608458) compared fresh connections and the proposed [three-line change](links.patch) on the same host and VM. Each worker opened a Git worktree, located a diagnostic in [T3 OS](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78), read the function, changed a test and required it to fail, made a distinct fix, ran the doctor suite in a clean checkout, compared the patch byte for byte with Git and sent it back for an independent application check. Each repair took eight separate SSH invocations. A group of four used four simultaneous clients on one VM.

| Ubuntu | Concurrent tasks | New connections, s | Reuse, s | Time saved |
| --- | ---: | ---: | ---: | ---: |
| [24.04](../52661608458/24.04/minimal/links.jsonl) | 1 | 2.986 | 1.699 | 43% |
| 24.04 | 4 | 4.123 | 2.527 | 39% |
| [26.04](../52661608458/26.04/minimal/links.jsonl) | 1 | 2.811 | 1.567 | 44% |
| 26.04 | 4 | 4.226 | 2.266 | 46% |

Each number is a median over four batches, alternating launch order. Timing starts without an open master. It ends after the last application check, before removing the worktrees. All 80 repairs passed. For each task the patch digest matched across all trials and connection modes. The host and guest communicated over QEMU's loopback port forwarding. Network distance and model inference are outside these timings.

The [launcher test](links.sh) started a second VM with its own OS disk, project disk and forwarded port. Both clients used the alias `worker`. Each read back its own marker through its master and a fresh connection. Their socket names differed. Closing the first master left the second available.

## Four tests using one port

In the same guests four HTTP servers each returned their own value from SQLite on five requests. Each test ran in a separate directory under `agent-check`. Testing sequentially used one job. The other cases used four. The [test](ports.py) checked the actual responses and required a bind error for any failed batch.

| Mode | [24.04](../52661608458/24.04/minimal/ports.jsonl) passed | Seconds | [26.04](../52661608458/26.04/minimal/ports.jsonl) passed | Seconds |
| --- | ---: | ---: | ---: | ---: |
| Same port, shared network | 4/16 | 0.151 | 4/16 | 0.144 |
| Same port, sequential | 16/16 | 0.236 | 16/16 | 0.212 |
| Same port, private networks | 16/16 | 0.091 | 16/16 | 0.085 |
| Separate ports | 16/16 | 0.085 | 16/16 | 0.080 |

Times are median seconds per batch of four. Prefer separate ports when the test allows them. For a trusted, loopback-only suite with a fixed port, prefix each command with `bwrap --unshare-net --dev-bind / / --`. That shares the host filesystem and devices and isolates the network. It needs permission to create user and network namespaces.

Run the [pinned workflow](https://github.com/imraghavojha/owndesk/blob/b0fc16b6c000bb289d2353b7a51a6368cbc3045c/.github/workflows/ci.yml) with `sshvm` on disposable KVM hosts. [The driver](links.py) contains the full repair and timing procedure.

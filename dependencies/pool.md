# Reusing a working directory or creating a fresh one

For a trusted worker that repeats a task at the same revision, an ordinary prepared Git worktree was fastest. Its dependencies and tool caches are already there. A temporary overlay started from a shared, read-only checkout at lower initial cost and discarded every change on exit. An ordinary copy of this large tree took much longer even when XFS could share the data blocks.

[The comparison](https://github.com/imraghavojha/owndesk/actions/runs/52625070280) ran on two fresh Ubuntu 26.04 workers. One used [XFS with reflinks](../52625070280/26.04/xfs/host.txt) like the [T3 OS home directory](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/lib/t3os/storage.sh). Another used [ext4](../52625070280/26.04/ext4/host.txt). Both used an isolated 12 GiB loop device and `noatime`. They have different CPUs. Compare the strategies within a worker.

## Cost before the first edit

| Filesystem | Setup | Seconds | CPU s | Disk MiB |
| --- | --- | ---: | ---: | ---: |
| xfs | One standalone seed | 7.17 | 7.90 | 758.2 |
| xfs | Four prepared worktrees | 9.11 | 19.03 | 2429.5 |
| ext4 | One standalone seed | 9.17 | 9.66 | 764.5 |
| ext4 | Four prepared worktrees | 17.82 | 24.83 | 2453.1 |

The seed supports copies and both overlay types. The reuse arm prepares four Git worktrees in parallel, independently of the seed. Both start from an existing local source and a warm pnpm store. Each setup ran once, with the seed first. Each workspace gets a regular offline install with lifecycle scripts disabled. The reported preparation times exclude downloading the original repository and filling the content store.

## Edit through verification

| Filesystem | Agents | Method | To export s | Through cleanup s | CPU incl. cleanup s | Extra disk MiB | Tmpfs MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| [xfs](../52625070280/26.04/xfs/pool.jsonl) | 1 | Reuse | 1.770 | 1.962 | 2.621 | 0.07 | 0.00 |
| [xfs](../52625070280/26.04/xfs/pool.jsonl) | 4 | Reuse | 3.471 | 3.828 | 13.606 | 0.28 | 0.00 |
| [xfs](../52625070280/26.04/xfs/pool.jsonl) | 1 | Copy | 7.854 | 8.950 | 8.456 | 43.03 | 0.00 |
| [xfs](../52625070280/26.04/xfs/pool.jsonl) | 4 | Copy | 13.665 | 18.017 | 47.112 | 194.30 | 0.00 |
| [xfs](../52625070280/26.04/xfs/pool.jsonl) | 1 | Temp overlay | 2.427 | 2.427 | 3.624 | 0.01 | 8.76 |
| [xfs](../52625070280/26.04/xfs/pool.jsonl) | 4 | Temp overlay | 4.914 | 4.915 | 17.964 | 0.05 | 35.05 |
| [xfs](../52625070280/26.04/xfs/pool.jsonl) | 1 | Disk overlay | 2.412 | 2.414 | 3.625 | 8.79 | 0.00 |
| [xfs](../52625070280/26.04/xfs/pool.jsonl) | 4 | Disk overlay | 4.980 | 4.986 | 18.145 | 35.14 | 0.00 |
| [ext4](../52625070280/26.04/ext4/pool.jsonl) | 1 | Reuse | 2.132 | 2.371 | 3.146 | 0.07 | 0.00 |
| [ext4](../52625070280/26.04/ext4/pool.jsonl) | 4 | Reuse | 4.546 | 4.983 | 16.852 | 0.30 | 0.00 |
| [ext4](../52625070280/26.04/ext4/pool.jsonl) | 1 | Copy | 9.504 | 10.339 | 9.996 | 1490.20 | 0.00 |
| [ext4](../52625070280/26.04/ext4/pool.jsonl) | 4 | Copy | 32.354 | 37.546 | 60.223 | 5960.82 | 0.00 |
| [ext4](../52625070280/26.04/ext4/pool.jsonl) | 1 | Temp overlay | 2.914 | 2.914 | 4.347 | 0.02 | 8.76 |
| [ext4](../52625070280/26.04/ext4/pool.jsonl) | 4 | Temp overlay | 6.040 | 6.041 | 22.257 | 0.06 | 35.05 |
| [ext4](../52625070280/26.04/ext4/pool.jsonl) | 1 | Disk overlay | 3.027 | 3.029 | 4.438 | 8.87 | 0.00 |
| [ext4](../52625070280/26.04/ext4/pool.jsonl) | 4 | Disk overlay | 6.140 | 6.152 | 22.472 | 35.49 | 0.00 |

Four balanced rounds per cell. The medians include checking starting state, editing a module and test, running upstream tests, staging the changes with an agent-specific note, and exporting a binary patch. Cleanup runs in parallel. Disk is the difference in allocated blocks on the isolated volume after sync, before cleanup. Tmpfs is measured in each disposable mount. The first two timing columns exclude the additional sync used for storage accounting and the independent patch verifier. CPU counts the service cgroup. The table excludes a warm-up per method that also required the new test to fail before the fix.

Both workspaces and the shared seed start at [this T3 Code revision](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44). All 168 edits produced the same 198 test outcomes. Reapplying each exported patch to a fresh Git index produced the expected tree. The 17 distinct expected trees cover the warm-up and four agents across four rounds. These are repetitions of a small source edit. They do not cover upgrading dependencies, switching revisions or arbitrary new files.

## When reuse pays off

Using one setup plus the median four-agent time through cleanup per batch, the four prepared worktrees overtake temporary views on batch two on XFS and batch nine on ext4. This is an estimate for this fixture. One setup observation and four measurements cannot establish a general break-even point.

In this controlled test the [driver](pool.py) knows exactly what the worker changes. It removes the test report and restores tracked changes only in the disposable fixture. Ignored caches remain. Never hand a used checkout to an unrelated agent or rely on Git to remove every side effect. A copy or overlay needs a stable, self-contained seed and tools compatible with that layout. See [the earlier comparison](overlay.md) for sparse worktrees and a smaller C project where copying was competitive.

Reproduce with `pool` in [the workflow](https://github.com/imraghavojha/owndesk/blob/90c51fc568dcafd63489ac3d08742733d2e6311b/.github/workflows/ci.yml). [The first attempt](https://github.com/imraghavojha/owndesk/actions/runs/52624561899) stopped during cleanup on the private OverlayFS work directory. The completed experiment used Python's temporary-directory cleanup for all methods.

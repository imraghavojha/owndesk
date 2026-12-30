# Separate agent edits from work in progress

[OwnDesk 4f19a04](https://github.com/imraghavojha/owndesk/commit/4f19a044c019c30bb72c6a1a4682409178400694) adds [`owndesk --snapshot`](https://github.com/imraghavojha/owndesk/blob/4f19a044c019c30bb72c6a1a4682409178400694/docs/agents.md#start-from-unfinished-edits). It copies the selected tracked files as they are on disk into a new, one-commit repository. The agent can return just its changes to a file the owner was already editing. The owner keeps their original index.

## Four workers, one unfinished edit

The [hosted comparison](https://github.com/imraghavojha/owndesk/actions/runs/52689198192) started with [T3 Code](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44), a 41,725-file Git tree. The [driver](owner.py) staged one change to a size limit, modified that same line again and left an unrelated local file. The first worker changed a different part of that same source file. Four workers each added a test, reproduced the intended failure, repaired the code and exported a checked patch. A combined check ran inside a worker. The original project then applied the result and ran the four checks again.

Median elapsed milliseconds from setup through the original project's final checks. Each row compares six runs per method with rotating order on the same machine. These are scripted Python and Node repairs. Model latency and network transfer are excluded.

| Host | Owner checkout | Worktree | Snapshot | Copy and init |
| --- | --- | ---: | ---: | ---: |
| [x86-64](../52689198192/24.04/owner.jsonl) | Full | 2914 | 1540 | 1490 |
| x86-64 | Sparse | 2620.5 | 1405.5 | 1337.5 |
| [Arm64](../52689198192/24.04-arm/owner.jsonl) | Full | 1519.5 | 703 | 678 |
| Arm64 | Sparse | 1357.5 | 649.5 | 622 |

All **72** runs gave every worker the same 53 files and checked their initial bytes. They preserved the owner's staged diff, kept the local file out of each worker, checked the eight delivered files and matched the same full-index diff digest. Reversing the delivery restored the original working changes. The [tested patch](snapshot.patch) matches the shipped executable and regression test.

- **Worktree** used `git stash create` once. With a sparse owner, native Git inherited its scope. With a full owner, the existing OwnDesk launcher created a sparse worktree and Git switched to the common base.
- **Snapshot** avoided repeated work with the large Git index. Creating the initial repositories, checking individual changes and combining patches all contributed to the 46–54% reduction.
- **Copy and init** used a precomputed list of exactly the right files, GNU cp and a new Git repository. It finished 3–5% faster than the snapshot. A directory name needs extra care. In a separate test, replacing a tracked parent directory with a symlink made cp copy from outside the source tree. Git rejected the path. The shipped command also accepts directories, selects tracked names and rejects missing inputs.

Use snapshots for self-contained tasks. Include applicable `.gitattributes` files so line endings and encodings survive checkout. Combine worker patches in a snapshot with the same baseline. Use a regular checkout for history, submodules or work that needs most files. The results do not compare live agent problem solving or installed operating systems.

## Alternatives

An [earlier comparison](https://github.com/imraghavojha/owndesk/actions/runs/52688722053) tested selecting an arbitrary base while creating a sparse worktree. That saved 110 ms on [x86-64](../52688722053/24.04/owner.jsonl) and 59 ms on [Arm64](../52688722053/24.04-arm/owner.jsonl) against switching after creation with a full owner. The [extra option](from.patch) was left out. That experiment stopped its timer before the original project's final tests. Compare methods only within a run.

To reproduce the 72-run comparison, dispatch `owner` on the [pinned workflow](https://github.com/imraghavojha/owndesk/blob/bc42313b3bb3e65bc6e6c61f0786c20effe41e45/.github/workflows/ci.yml). The [earlier workflow](https://github.com/imraghavojha/owndesk/blob/45fbc0edd05016729d4587863c01e7f8d31ced58/.github/workflows/ci.yml) retains the original timer and worktree comparison.

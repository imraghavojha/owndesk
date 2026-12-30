# Four workers on a shallow checkout

[OwnDesk c5ddadf](https://github.com/imraghavojha/owndesk/commit/c5ddadfba3073759eef156054071d4c7d3c7c177) lets Git recognize the source objects even when a shallow checkout has a detached HEAD and no named references. The verification clone borrows the source object directory. Its template names the chosen base commit during clone negotiation, then the helper deletes that temporary reference before running user checks. Nothing is registered in the original project.

## Result

The [paired run](https://github.com/imraghavojha/owndesk/actions/runs/52685338507) compared [the previous version](https://github.com/imraghavojha/owndesk/commit/f168d6c55ec1dc4cf122cb3fad96937a08b3d157) and the [tested change](ref.patch) eight times each per host, alternating order. Times are median seconds. The final check is part of total elapsed time.

| Host | Version | Combined check | Complete assignment |
| --- | --- | ---: | ---: |
| [x86-64](../52685338507/24.04/assignment.jsonl) | Previous | 4.751 | 5.162 |
| x86-64 | Updated | 0.486 | 0.889 |
| [Arm64](../52685338507/24.04-arm/assignment.jsonl) | Previous | 5.380 | 5.820 |
| Arm64 | Updated | 0.562 | 0.997 |

Each trial started from a [T3 Code checkout](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44) with 41,725 tracked paths. The owner staged an edit, changed that line again and had an unrelated local file. Four concurrent workers received ten selected files. Each added a failing test, improved a different diagnostic and exported a checked patch. The owner combined all four edits with the in-progress change and ran the upstream Python and Node tests on the result. The measured interval includes packaging, reconstruction, worker copies, edits, tests and final combined verification. It excludes initial setup of the owner, network latency, the independent replay below and teardown. Calls were scripted. Model time and accuracy are outside this experiment.

## Why the change helps

An [initial experiment](https://github.com/imraghavojha/owndesk/actions/runs/52683654610) varied how the workers received files. A filtered Git fetch moved about 1.62 MB. A single-commit Git bundle took 38.6 kB. A gzip tar archive of current files took 35.9 kB. The [x86-64](../52683654610/24.04/assignment.jsonl) and [Arm64](../52683654610/24.04-arm/assignment.jsonl) totals were dominated by the same five to six seconds at the end. Transfer counts for Git use pack bytes and any extra working patch. They exclude protocol framing.

[Tracing the final verifier](https://github.com/imraghavojha/owndesk/actions/runs/52684415578) showed that Git repacked and indexed the repository even though it could already read the objects locally. The clone alone took [5.01–5.08 s on x86-64](../52684415578/24.04/trace.txt) and [4.85–4.89 s on Arm64](../52684415578/24.04-arm/trace.txt). The change removes this transfer. A checkout with a local branch at HEAD can already avoid it. No general speedup for other checkout types follows from these results.

## Independent verification

The [first paired run](https://github.com/imraghavojha/owndesk/actions/runs/52684952873) failed the raw patch digest check on [both](../52684952873/24.04/assignment.jsonl) [hosts](../52684952873/24.04-arm/assignment.jsonl). Git [chooses abbreviation length using an object count estimate](https://github.com/git/git/blob/v2.56.1/odb.c#L913-L945). With the redundant pack, Git used nine characters for the object IDs. After the change it used eight.

The [final driver](assign.py) replays the five inputs in order in a private index. It independently applies the combined patch from HEAD and compares the complete trees. It checks the emitted diff line by line against Git's full-index output, including file modes. Every shortened ID must be a prefix of the corresponding full ID. All 32 executions gave the same tree and the same SHA-256 digest for the full-index patch. Raw digests were stable within each version and matched those of the earlier failed run. The source checkout retained its staged and unstaged edits.

To repeat, dispatch `assignment` on the [pinned workflow](https://github.com/imraghavojha/owndesk/blob/d2c98291c9e41e3b9c940e2360aa7c533436cd10/.github/workflows/ci.yml). It uses [Git 2.56.1 on both architectures](../52685338507/24.04-arm/host.txt). The regression test also failed before the change and passed after it on Git 2.43.0 and 2.56.1 locally.

## Keep the normal index

A second experiment changed only the index on the temporary checkout that runs the final tests. The [first run](https://github.com/imraghavojha/owndesk/actions/runs/52686908489) finished [24 Arm64](../52686908489/24.04-arm/assignment.jsonl) and [six x86-64](../52686908489/24.04/assignment.jsonl) assignments. On x86-64 the seventh combined check, on the existing implementation, exceeded 75 seconds. The logs do not identify the cause.

A [repeat with process diagnostics](https://github.com/imraghavojha/owndesk/actions/runs/52687456787) completed all 48 assignments. Each host ran both transfer methods six times per version. Every completed assignment in both runs produced the original tree and full-index digest.

| Host | Normal index, total median | Sparse index, total median |
| --- | ---: | ---: |
| [x86-64](../52687456787/24.04/assignment.jsonl) | 845 ms | 855.5 ms |
| [Arm64](../52687456787/24.04-arm/assignment.jsonl) | 1017 ms | 1036 ms |

These measurements give no reason to change the default. To repeat this comparison, use `assignment` with the [diagnostic workflow](https://github.com/imraghavojha/owndesk/blob/1aa641833e2619f5b3f9518ea15481d1664f8f32/.github/workflows/ci.yml).

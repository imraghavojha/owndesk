# Running the installed Codex client

**Group related, predictable operations.** In [the same guest](../52604664408/26.04/integrated/crossover.jsonl) this cut elapsed time by 46–49% on all three profiles. T3 OS can use the same technique. We did not find a reliable system speedup from changing the startup scripts.

## Same guest, rotating order

[Run 52604664408](https://github.com/imraghavojha/owndesk/actions/runs/52604664408) used [one installation](../52604664408/26.04/integrated/installed.jsonl) of the [full overlay](https://github.com/imraghavojha/owndesk/tree/6ea1e7e18d40a7f161b412e570e4f73c1c9144fd) in the upstream KVM test with six virtual CPUs and 10 GiB RAM. The [client](../52604664408/26.04/integrated/host.txt) was Codex 0.180.0. The [driver](crossover.py) alternated three profiles in all six orders within each task, session count and request pattern. Every client started with a fresh home and a copy of the normal release notice cache.

* **Stock** used the verified T3 OS manifest, shell hook and release CLI. The three added executables remained on disk and were never invoked.
* **OwnDesk** used the installed configuration, including the additional shell instructions.
* **Startup patch** used the OwnDesk instructions, a simpler check for the session key and fewer eager Python imports in the release CLI. The [patch](startup.patch) passed the upstream CLI and shell unit tests. It remains an experiment.

Each cell sums 24 runs through the last response. CPU includes client shutdown. The last two columns compare pairs matched by request pattern, task, seed and concurrency. A ratio above 1 favors the row.

| Profile | Separate, s | Grouped, s | Separate CPU, s | Grouped CPU, s | Median stock / row | Elapsed wins vs stock |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 44.680 | 22.654 | 116.118 | 52.684 | 1.000 | — |
| OwnDesk | 45.038 | 24.221 | 115.639 | 53.047 | 0.991 | 17/48 |
| Startup patch | 44.112 | 23.357 | 115.359 | 52.197 | 1.008 | 26/48 |

Grouping won all 24 pairs within each profile. There were 1,440 verified operations per profile. The [workloads](https://github.com/imraghavojha/owndesk/blob/e2beecab4028a767a55c68f8eeecdc3fac4b303e/bench/agents/workloads.py) cover a small Git repair with a failing and then passing test, and analysis of 3,000 rows in JSON Lines and SQLite. The [harness](../shared/trial.py) starts one app server with one or four concurrent threads, each in its own workspace. Each thread runs three turns of four operations. The grouped case sends one request per turn and checks each result. The repair uses workspace-write isolation and the analysis uses read-only isolation. The grader also reads back the exact source and file list after each repair.

A local provider sends fixed tool calls. This isolates the client and tool path and removes model reasoning, remote latency and tool choices. The replay disables optional integrations and does not exercise a signed-in desktop. A real agent may need to see a result before choosing its next step. See [live tasks](../live/README.md) for the separate question of whether agents finish their work.

## Independent installations

[Run 52601555019](https://github.com/imraghavojha/owndesk/actions/runs/52601555019) booted the release and the integrated image on different runners. The [first driver](native.py) used empty home directories with no prefilled release notices. Both installations completed all 960 operations. Times sum 16 runs per request pattern.

| Installation | Separate, s | Grouped, s | Separate CPU, s | Grouped CPU, s |
| --- | ---: | ---: | ---: | ---: |
| [T3 OS](../52601555019/26.04/release/native.jsonl) | 38.587 | 19.875 | 97.154 | 46.561 |
| [OwnDesk](../52601555019/26.04/integrated/native.jsonl) | 42.327 | 22.164 | 103.411 | 48.308 |

The different host speeds and first-use work make this comparison unsuitable for attributing the difference to the overlay. That motivated the same-guest test above.

To reproduce, dispatch the [workflow](../.github/workflows/ci.yml) with `native` or `crossover`. Use the experiment revisions [12fa852](https://github.com/imraghavojha/owndesk/tree/12fa852f5be302bd6a480b49b7098fe1b4f478a0) and [c9bd4b1](https://github.com/imraghavojha/owndesk/tree/c9bd4b14045138a63ca9ef567cc61d0ff4373699) respectively. The release archive is pinned. The current installer can download newer client versions.

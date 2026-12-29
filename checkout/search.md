# Searching code

[Run 52581513796](https://github.com/imraghavojha/owndesk/actions/runs/52581513796) ran the [search driver](search.py) on two four-CPU workers, [Ubuntu 24.04](../52581513796/24.04/host.txt) with ripgrep 14.1.0 and [Ubuntu 26.04](../52581513796/26.04/host.txt) with ripgrep 15.1.0. These are different hosts. Compare strategies within each row.

For each checkout, search for one symbol or for three related symbols. All invocations use fixed strings, line numbers, file names, no headings and no color. Parallel workers each have their own clone. Each strategy gets one warm-up and eight measured rounds in rotated order. Elapsed time includes command startup, dispatch and collecting complete output. The CPU field in the raw data sums child usage. Verification runs outside timing. The 768 timed batches completed 2,880 processes. Every run returned the same set of matching file names, line numbers and line text as the corresponding reference on both workers. The driver sorts and hashes the unique lines. It allows order changes and collapses a line that matched more than one pattern.

For all the matching lines across three symbols in the same scope, try a single search. For example, in the pinned Django checkout run

```sh
rg -nF -e prefetch_related_objects -e get_prefetch_queryset -e _prefetch_related_lookups django tests
```

One combined scan was 1.28–2.90× as fast as launching the three searches concurrently, and used 61–68% less child CPU. This comparison applies when the union is what you need. Keep separate queries when you need per-pattern counts, different scopes or different search options. The technique works on either operating system.

## Median batch time in milliseconds

One, 1 thread and 2 threads search for the first symbol. Serial and parallel run three default searches. Group, group 1 and group 2 use three patterns in one search at the default, one and two threads respectively.

| Ubuntu | Tree | Agents | One | 1 thread | 2 threads | Serial | Parallel | Group | Group 1 | Group 2 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 24.04 | django | 1 | 41.40 | 109.99 | 56.23 | 124.49 | 115.75 | 42.76 | 111.38 | 57.03 |
| 24.04 | django | 4 | 160.04 | 167.28 | 163.54 | 474.66 | 470.81 | 162.44 | 171.66 | 166.38 |
| 24.04 | t3code | 1 | 20.14 | 42.42 | 25.18 | 57.49 | 50.68 | 22.54 | 48.76 | 28.02 |
| 24.04 | t3code | 4 | 70.09 | 63.94 | 67.05 | 202.12 | 203.14 | 78.75 | 73.99 | 76.17 |
| 24.04 | owndesk | 1 | 4.10 | 3.22 | 4.30 | 13.79 | 7.14 | 5.21 | 3.46 | 4.49 |
| 24.04 | owndesk | 4 | 8.12 | 5.96 | 7.31 | 22.59 | 20.71 | 8.65 | 6.30 | 7.73 |
| 26.04 | django | 1 | 36.70 | 98.58 | 53.08 | 108.60 | 98.11 | 36.49 | 99.93 | 53.96 |
| 26.04 | django | 4 | 132.83 | 128.06 | 130.73 | 395.22 | 393.41 | 135.65 | 130.20 | 133.08 |
| 26.04 | t3code | 1 | 17.69 | 41.20 | 24.64 | 55.13 | 44.51 | 20.13 | 45.30 | 26.22 |
| 26.04 | t3code | 4 | 58.61 | 54.26 | 56.84 | 171.42 | 170.34 | 65.15 | 60.41 | 62.79 |
| 26.04 | owndesk | 1 | 4.91 | 3.23 | 4.02 | 13.14 | 5.76 | 4.49 | 3.37 | 4.22 |
| 26.04 | owndesk | 4 | 7.34 | 5.32 | 6.31 | 18.56 | 17.42 | 7.47 | 4.93 | 6.43 |

Raw measurements cover [Django 24](../52581513796/24.04/django.jsonl), [Django 26](../52581513796/26.04/django.jsonl), [T3 Code 24](../52581513796/24.04/t3code.jsonl), [T3 Code 26](../52581513796/26.04/t3code.jsonl), [OwnDesk 24](../52581513796/24.04/owndesk.jsonl) and [OwnDesk 26](../52581513796/26.04/owndesk.jsonl). To reproduce, select `search` in the [manual workflow](../.github/workflows/ci.yml).

## Cross-check on another worker

An independent Codex cloud test used ripgrep 15.2.0 with four CPUs of quota and five visible CPUs on tmpfs. It used the same [Django revision](https://github.com/django/django/tree/ee36e101e8f8c0acde4bb148b738ab7034e902a0) and different queries. It reported 750 invocations including warm-ups over one and four checkouts with 24 measured rounds per combination. No output comparisons failed. The cloud worker returned a summary only.

| Query | Processes | Default ms | One thread ms | Two threads ms |
| --- | ---: | ---: | ---: | ---: |
| 983 lines matching QuerySet | 1 | 50.26 | 71.65 | 32.42 |
| 983 lines matching QuerySet | 4 | 66.66 | 91.50 | 59.72 |
| 56 files matching select_related | 1 | 50.64 | 73.71 | 31.68 |
| 56 files matching select_related | 4 | 68.68 | 94.40 | 69.73 |

Two threads helped a single search on this worker and slowed many single searches in the hosted trials. There is no global worker-count override.

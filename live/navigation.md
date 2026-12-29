# Does a head start on source search improve repairs?

**No clear advantage in 64 cloud attempts.** The two approaches agreed on 31 of 32 paired outcomes. One additional fluentd attempt passed with suggested source locations. Search was faster in exactly half the pairs. We have kept the search experiment outside the installer.

| Context | Repairs | Total worker seconds | Median seconds | Correct target tests | Preserved tests |
| --- | ---: | ---: | ---: | ---: | ---: |
| Issue and checkout | 25/32 | 3,809.86 | 95.46 | 35/40 | 2,578/2,580 |
| Plus up to eight lines | 26/32 | 3,847.09 | 93.65 | 36/40 | 2,578/2,580 |

Each [prediction](predictions.jsonl) is an ordered set of exact edits converted to a unified diff. All 64 applied. Each approach touched a file in the reference solution in 30/32 attempts. That proxy misses important failures. All four Preact attempts fixed both target tests but lost one of the 24 existing checks. All four Requests and all four Gin attempts missed a target. Each task counts equally regardless of the number of tests. The 862 xarray checks dominate the aggregate preserved-test count.

## Results by issue

A rank is the first suggested file also changed in the reference patch. A dash means no match. The links open the actual grades for each group, including the initial failure and published fix.

| Issue | Targets | Existing | Rank | Plain | Search |
| --- | ---: | ---: | ---: | ---: | ---: |
| [astropy__astropy-7166](../52627462126/24.04/grade.jsonl) | 1 | 6 | 1 | 2/2 | 2/2 |
| [mwaskom__seaborn-3187](../52628082981/24.04/grade.jsonl) | 2 | 248 | 1 | 2/2 | 2/2 |
| [psf__requests-1142](../52628082981/24.04/grade.jsonl) | 1 | 5 | 4 | 0/2 | 0/2 |
| [pylint-dev__pylint-6386](../52628082981/24.04/grade.jsonl) | 1 | 7 | 3 | 2/2 | 2/2 |
| [pytest-dev__pytest-7982](../52628082981/24.04/grade.jsonl) | 1 | 78 | 6 | 2/2 | 2/2 |
| [pydata__xarray-4094](../52628082981/24.04/grade.jsonl) | 1 | 862 | 6 | 2/2 | 2/2 |
| [redis__redis-12272](../52628082981/24.04/grade.jsonl) | 2 | 10 | — | 2/2 | 2/2 |
| [preactjs__preact-4436](../52628082981/24.04/grade.jsonl) | 2 | 24 | — | 0/2 | 0/2 |
| [google__gson-1093](../52628972973/24.04/grade.jsonl) | 1 | 4 | 2 | 2/2 | 2/2 |
| [tokio-rs__axum-691](../52627462126/24.04/grade.jsonl) | 1 | 0 | 2 | 2/2 | 2/2 |
| [gin-gonic__gin-3227](../52627462126/24.04/grade.jsonl) | 1 | 0 | 3 | 0/2 | 0/2 |
| [rubocop__rubocop-13431](../52627462126/24.04/grade.jsonl) | 2 | 6 | — | 2/2 | 2/2 |
| [fluent__fluentd-4030](../52628082981/24.04/grade.jsonl) | 1 | 4 | 2 | 1/2 | 2/2 |
| [jqlang__jq-2750](../52628082981/24.04/grade.jsonl) | 1 | 28 | — | 2/2 | 2/2 |
| [laravel__framework-51890](../52628082981/24.04/grade.jsonl) | 1 | 8 | 5 | 2/2 | 2/2 |
| [sharkdp__bat-1892](../52628082981/24.04/grade.jsonl) | 1 | 0 | 1 | 2/2 | 2/2 |

## What ran

We used six repositories from [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a) and ten from [SWE-bench Multilingual](https://huggingface.co/datasets/SWE-bench/SWE-bench_Multilingual/tree/846e647b9f33c0b51b739d005d13d85493c9af09). Within these repositories we excluded the earlier repair tasks, kept issue descriptions between 131 and 4,499 characters, and selected one per repository by the lowest SHA-256 of `owndesk-locate-1:<instance_id>`. This is a small, selected sample of public problems. The model may have seen related code before.

Both arms gave GPT-6.3 Astra High the problem statement and a link to the GitHub source archive for the base commit. The prompt allowed only that archive and disposable local work and asked for exact source edits with no test edits. Neither arm received the evaluation tests, reference patch or reference paths. The second arm added the output of [locate.py](locate.py) on the pre-fix tree. This runs one fixed-string ripgrep search and ranks files by term rarity, matches in paths and issue-title terms. It has no repository index, model call or project rules. The 32 hints totaled 28,440 bytes.

The cloud client was `codex exec --cloud --model gpt-6.3-astra --effort high`. Each round used two groups of 16 requests, alternating which arm launched first within each pair and reversing order in the second round. The clock runs from starting the local client through completion, including network, queues and model time. We charged each search attempt for its local lookup, measured once per issue and reused in both rounds. Two launch failures in the second round were retried, one per arm. Their elapsed time starts with the original launch. Totals sum overlapping durations. They exclude grading. This compares context strategies on cloud workers. It cannot establish a speed difference between operating systems or isolate model latency.

## Independent checks

Run `python3 live/score.py` from the root of this evidence branch to check all [patch digests and outcomes](score.py). Every issue has six fresh containers. For each, the original checkout failed the required tests and the historical patch passed every required test. The four candidate grades needed all targets and every listed prior test to pass, with no missing cases. The Gson baseline stopped after the first failed command, so it has four unobserved prior tests. All five tests were observed on each fixed submission.

To run the actual tests, use the `repairs` job in the [workflow](https://github.com/imraghavojha/owndesk/blob/01f180d57265f3f1ffb2c55c0bd1019601ba8c77/.github/workflows/ci.yml) on disposable Linux hosts. [grade.py](grade.py) checks both dataset hashes, uses [pinned container digests](pins.json), applies the hidden test patch, and runs the SWE-bench 4.1.0 harness scripts or the multilingual dataset's evaluation script. Evaluated processes get no network, host credentials or capabilities. The [pilot](https://github.com/imraghavojha/owndesk/actions/runs/52627462126) and [second group](https://github.com/imraghavojha/owndesk/actions/runs/52628082981) covered 15 projects successfully. The Gson image lacked a Maven provider. The [first retry](https://github.com/imraghavojha/owndesk/actions/runs/52628722233) could not read its files. The [completed retry](https://github.com/imraghavojha/owndesk/actions/runs/52628972973) staged [nine checksum-verified files](mvn.sha256) read-only before running the same offline grader.

# Reproduction advice in live repair tasks

The same **25 of 32 issues** passed in all four attempts. Seven issues failed in all four. We left the extra instructions out of the product.

The [128 patches](probe.jsonl) came from Codex cloud workers using `gpt-6.3-astra` with high reasoning effort. Each issue ran twice with a plain task description and twice with this additional paragraph.

> For a bug fix, try to reproduce the failure and check one nearby behavior that should still work. When practical, run the same checks before and after your edit.

| Instructions | Repairs | Target tests | Preserved tests | Last attempt median | All attempts median |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plain | 50/64 | 60/82 | 3,100/3,112 | 92.05 s | 99.82 s |
| Extra paragraph | 50/64 | 60/82 | 3,099/3,112 | 97.49 s | 99.83 s |

The extra paragraph was faster in 30 of 64 pairs on the last attempt and 29 pairs including delays. Eleven requests needed 19 launch retries. Summed elapsed seconds for plain versus additional guidance were 7,188 versus 7,468 for final attempts and 15,693 versus 17,845 including launch delays. Simultaneous requests overlap. Service availability dominates the second total.

## Scope

We used ten issues from SWE-bench Verified and 22 from SWE-bench Multilingual. Starting from issues with descriptions of 160 to 3,200 characters, excluding previously attempted issues, we selected one candidate per repository by the lowest SHA-256 of `owndesk-repro-1:` followed by the instance ID. This run covers 32 of those 51 candidates. The exact IDs, arm labels and patches are in the data. These are issue-level tests of guidance. They cannot establish an operating system speedup.

Both arms were asked to fix the issue, keep changes minimal and check them. Workers had the original issue and an HTTPS URL for the pinned source archive. They could run disposable local checks. They were instructed to avoid installs, other external sources and test changes and to return exact source edits. We converted these to diffs and ran the hidden tests separately. These conditions measure what workers can accomplish with the files and tools available to them. They do not give them a fully provisioned project.

## Verify

Run `python3 live/score.py probe` from the evidence branch. [The scorer](score.py) matches all patch digests to their actual grades, checks a failing base and a passing reference for every issue, rejects missing test outcomes and recomputes the table. [The workflow](../.github/workflows/ci.yml) with suite `probe` and sample indices 0 through 31 reruns the [grader](grade.py) in [pinned containers](probe-pins.json) without network access during evaluation.

All 192 final grades are available in [group one](../52640073449/24.04/grade.jsonl), [group two](../52633716730/24.04/grade.jsonl), [group three](../52634135599/24.04/grade.jsonl) and [the Jekyll rerun](../52634749674/24.04/grade.jsonl). The dataset put the relevant Jekyll scenario in the reference patch, so the grader supplies that test to the base and every candidate. Seven required results were missing from each jq candidate and count against the scores. The Redis reference and all four candidates passed the 13 specified tests and each had three failures outside that list.

The seven consistently unresolved issues were in seaborn, pytest, SymPy, PhpSpreadsheet, fluentd, jq and Jekyll.

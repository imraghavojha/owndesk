# Live coding tasks with a patch handoff

We asked Codex CLI 0.180.0 with GPT-6.3 Astra High to fix issues from [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a). Only the submitted patch counted. [The 30 records](delivery.jsonl) include both successful and failed repairs. They contain aggregate measurements, task IDs and public base revisions.

## Four additional issues

These tasks were held out from the initial handoff trials. Some also appear in prior experiments. One run per issue and profile gives a small sample. Each profile occurred once in each position. Times in seconds include model responses and commands through the end of the session. They exclude preparing the checkout and external grading.

| Issue | T3 OS profile | OwnDesk quiet | OwnDesk summary | Summary and ordered edits | Upstream result for all four |
| --- | ---: | ---: | ---: | ---: | --- |
| pytest 10081 | 59.96 | 93.58 | 53.31 | 83.88 | Passed |
| Django 16819 | 74.06 | 49.86 | 86.47 | 76.21 | Passed |
| pytest 10356 | 108.10 | 112.62 | 161.15 | 112.39 | Failed |
| Django 15128 | 217.91 | 151.94 | 124.57 | 97.80 | Passed |
| Total | 460.04 | 408.00 | 425.51 | 370.27 | 3 of 4 each |

| Profile | CPU s | Shell commands | File change events | Output tokens |
| --- | ---: | ---: | ---: | ---: |
| T3 OS | 76.69 | 48 | 12 | 15,408 |
| Quiet | 94.25 | 51 | 11 | 12,092 |
| Summary | 92.82 | 54 | 13 | 12,610 |
| Summary and ordered edits | 72.83 | 45 | 3 | 11,117 |

The ordered-edit instruction had the lowest total time but beat T3 OS on only the last issue. It encouraged edits through shell commands, leaving fewer changes visible as distinct file events. It was left out of the default guide. The [opt-in test summary](https://github.com/imraghavojha/owndesk/commit/f168d6c55ec1dc4cf122cb3fad96937a08b3d157) lets agents read the end of a successful check while exporting a patch. The sample does not establish a consistent time advantage for that option.

On pytest 10356 every agent wrote a regression test that changed from failing to passing. All four failed the independent upstream assertion about inherited marks. The prior checks passed in all four profiles, 471 per profile. A new regression test alone would have overstated success.

## Method

All sessions ran serially on the same Linux host in fresh user scopes. Each received a clean repository at the named revision, the original issue, a prepared environment and the syntax for focused tests. The request was to fix the issue, add a regression, save a minimal `handoff.diff`, verify it against clean HEAD, leave local edits uncommitted and report the actual outcome. The agents were instructed to stay in the checkout except for installed tools and dependencies. They had workspace-write isolation, automatic approval review and no search, memory or subagents. Remaining host work, model variability and time spent on temporary test configuration affect these results.

- The T3 OS profile uses the shell hook and four relevant headless and resource instructions from [T3 OS](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78), with shell snapshots off. This is a profile comparison on one host.
- Quiet uses [06cfbc6](https://github.com/imraghavojha/owndesk/tree/06cfbc6d043361b35fce549a558cebc87a587e1e). Summary uses [f168d6c](https://github.com/imraghavojha/owndesk/tree/f168d6c55ec1dc4cf122cb3fad96937a08b3d157) and its shell guidance. The fourth version additionally suggests ordering an edit and a known focused check within a single call and stopping on edit failure.
- An independent checkout received the submitted patch via `git apply --index`. Its changed test modules had to pass and then fail with the implementation restored. A separate checkout got the submitted library changes plus the upstream test patch. The grader required a zero exit and all named baseline and target checks. Test processes ran with isolated filesystems and networking disabled.
- Django reports some method names twice inside an identifier on Python 3.11. The original parser shortened all such names, dropping 19 matches for Django 16819. Rescoring accepts the exact or shortened identifier in the same logs across every profile. The parser also reproduced all seven original Django baseline failures and passing counts. No model turn was repeated to correct a score.
- The 14 exploratory records cover Flask 5014, pytest 10051 and Django 15503. All passed. The pilot summary guide preceded the explicit note about checking the Git tree. Some trials also tested the ordered-edit sentence. The exploratory groups have different task mixes. An earlier setup attempt used an incompatible test manifest and is excluded.

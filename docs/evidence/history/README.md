# Finding the evidence

See [the release review](../../round2.md) for the decision. The [round one log](../../experiments.md) starts with the original service and the [round two log](../../round2-experiments.md) starts with the first optimized release. Their rows give the question, change, measurements, failure evidence and decision. The [verification guide](../../verification.md) maps user promises to checks and explains replay limits.

## Which build

| Reference | Commit | What to look for |
|---|---|---|
| Original main | `7235f46117b46d11222d0162d95fe602c10c90d2` | Original control. Its own tests do not include the new measurement system. |
| First measured build | `50d9aa8aba7aa702f6b5ce653a6f84c5ca6bdd1e` | Ten full comparisons in the [first report](../../results.md) and [tables](../../measurements.md). |
| Prior optimized release | `3850c0fb7bb1e76729d669172952ab87383b0400` | The same installed code with additional diagnostics and stricter grading. This is the default control for round two. |
| Before cleanup | `e99abd9f8c0c345c74220965e6445e0fdee9ea88` | [Archived comparison](https://github.com/imraghavojha/owndesk/blob/a97466f4a64435547cd519615723c492514cc28c/docs/round2.md) in `a97466f4a64435547cd519615723c492514cc28c`. Includes older code, failures and reproduction commands. |
| After maintainability review | `b1ab44bf2ba7a0723cea3ba22642bb6720d38d54` | [Archived rc.2](https://github.com/imraghavojha/owndesk/blob/b90afc9d075d0c2055d65117cbf594189882aca8/docs/round2.md) with a failed four-desktop browser trace and a reproduction of a race with the reaper. |
| Release candidate | `e34dc636a937afc60cfca2ed12c47369eeb73c3c` | Exact source, CI, installer and package. The review commit above it adds documentation and evidence only. |

## How to read the indexes

* [Runs](runs.csv) lists each OwnDesk CI workflow from [the initial provisioning attempt](https://github.com/imraghavojha/owndesk/actions/runs/48953118936) through the frozen candidate. One row is one workflow. Matrix jobs such as `extended` share a run ID. The first 18 pushes also ran installed tests. Their suite combinations and job outcomes, plus the first manual extended dispatch, are preserved in the table. Later review branch pushes ran only the fast checks. The revised workflow also runs installed checks on ordinary PRs and pushes to main. `result` is GitHub's workflow conclusion. Failures include environment setup, instrument bugs, deliberately failing tests, faults on either arm and errors after the last measurement. Success alone does not establish an improvement.
* [Revisions](revisions.csv) lists each of the 468 commits after main across the working branches through the freeze, including the commits with no CI dispatch. `branch` is a nearby branch containing the commit when the index was made. Use the **SHA** even if the branch moves. Parent and tree columns identify equivalent trees, cherry-picks and isolated trials. `in_prior` and `in_rc` denote Git ancestry. Changes reverted or replaced later in that history are still ancestors. Use the final tree and decision log to determine what shipped.
* A `note` or `notes` value gives a path relative to `docs/` with GitHub line numbers at the review commit, or a direct link to the previous archive. A blank run reference can be located by SHA, by the [final inventory](../round2/attempts.csv), or via the revision index. A commit recording a reviewed synthetic action belongs to the preceding controller run named in its subject. These are individual test turns. Count live sessions from the [player table](luna.csv).
* `selected_control`, `requested_order` and `seed` are recorded when known from dispatch records. `original` means A first, `candidate` means B first. Only relevant suites use these flags. An early pilot may use an immediate parent or an alternative build for A. `observed_A` is the revision actually present in the JSONL, `first_row` its first recorded arm. For profiles, a revision equal to the workflow head is B. Missing metadata stays blank. A blank never means zero attempts, skipped checks passing or a default inferred after the fact.
* `jsonl_rows` counts original records if available, including partial trials. `negative_grades` counts false `success` or `ok` fields, if defined for every row. Their units vary by experiment. They can include the intentionally faulty arm. No comparison or success rate should pool those columns across suites. The [final data](../round2/runs.csv) and [installed events](../checks/) are retained separately. The last columns retain the CPU, kernel, Chrome version, host KiB, pinned logical CPUs and slice quota/period where an archived runner record was available. The digest is SHA-256 over the original JSONL bytes if retrieved. Detailed historical Actions logs and unarchived pilot attachments may expire.

## Reproduce a measurement

Start with a full clone. Inspect the revision first. Pick a comparison in `runs.csv` and use the **tested workflow head**, which supplies the driver for both installations. The following example is for the previous optimized control. On a **fresh disposable** Ubuntu 24.04 VM with Google Chrome and no personal profiles, run the following from the full checkout. The script uses sudo for VM provisioning, creates the disposable test user and runs the normal installer.

```sh
revision=e34dc636a937afc60cfca2ed12c47369eeb73c3c
mkdir -p work
git worktree add --detach work/experiment "$revision"
cd work/experiment
git show -s --format='%H %s'
tests/verify/ubuntu.sh compare suite 17 original optimized
```

Reverse the order with `candidate` on a **new** VM. Replace `optimized` with `main` for the other control. See [the plan and limits](../../verification.md#reproduce-the-resource-comparison). For an older experiment, check the interface in the old workflow and scripts. Some older branches do not support a control argument. Some exploratory suites ran only on their diagnostic branch. For an existing GitHub workflow within the rerun window, `gh run view RUN_ID --repo imraghavojha/owndesk` shows the jobs. `gh run rerun RUN_ID --repo imraghavojha/owndesk` repeats the original workflow with its original inputs. Use this only for authorized deterministic tests on free standard runners. Dynamic agent turns need a separate player and authorization. The release does not depend on those branches or on access to a model.

```sh
# Check installed source equivalence between the two round-one references.
git diff --exit-code 50d9aa8 3850c0f -- AGENTS.md bin config install.sh lib mcp systemd
# Look at the product delta, excluding the experiment harness.
git diff --stat 3850c0f e34dc63 -- AGENTS.md bin config install.sh lib mcp systemd
git diff --stat 7235f46 e34dc63 -- AGENTS.md bin config install.sh lib mcp systemd
```

Two entries were local only. The tree at `2459bc9` matches `6d745c2` exactly. The [rejected deferred lock trial](602c16d.patch) is saved as a zero-context diff against `3fdd7ed`. It interfered with prompt reattachment on Xvfb. To inspect its original tree without applying it to the release, use a temporary index in a checkout of the review branch.

```sh
(
    set -eu
    mkdir -p work
    scratch=$(mktemp -d "$PWD/work/check-index.XXXXXXXX")
    export GIT_INDEX_FILE="$scratch/index"
    git read-tree 3fdd7ed
    git apply --cached --unidiff-zero docs/evidence/history/602c16d.patch
    git write-tree
)
```

The printed tree should match the `602c16d` row in `revisions.csv`. The release uses the lease-based recovery described in the [input trials](../../round2-experiments.md#repeated-rich-copies-first-actions-and-client-overlap).

## Lightweight supervisor comparison

[Two installed comparisons](supervisor/pair/) and [two frame trials](supervisor/frames/) on the historical `cloud/owndesk-mcp-duel` branch preserve the Python versus Rust decision separately from both release comparisons. They are the original numeric artifacts, compressed without changing the JSONL. A is [light Python](https://github.com/imraghavojha/owndesk/commit/e8bc52507536627d7d1912d831ef8bba4075c1c9), B is [the initial Rust comparison](https://github.com/imraghavojha/owndesk/commit/04ef1e2e1cda32270bbddd213fdc3d6c1b8d835e). The four jobs used the driver at B. Use the `pair` and `frames` plans there to reproduce on disposable machines in each order. That driver predates full lifecycle CPU accounting. Current release readers reject its format. A [separate pair of frame runs](supervisor/threshold/) tested the later Rust allocator change against the original SDK at `3850c0f`. Their [driver](https://github.com/imraghavojha/owndesk/commit/47dd8d0827b179b0d5b9e883525169259b052b26) at `47dd8d0` used the same product code as `67e99a4` on B. The following offline check needs only the archived data and Python. It reports medians for one fresh desktop, then the default allocator and a detailed image. End memory and growth use the last frame of each of four sessions. Wall time uses all 48 detailed frames per build.

```sh
python3 -B - <<'PY'
import csv, gzip, hashlib, json
from pathlib import Path
from statistics import median

base = Path("docs/evidence/history")
with (base / "runs.csv").open() as stream:
    expected = {r["run"]: r["sha256_jsonl"] for r in csv.DictReader(stream)}

def records(plan):
    for path in (base / "supervisor" / plan).glob("*.jsonl.gz"):
        data = gzip.decompress(path.read_bytes())
        assert hashlib.sha256(data).hexdigest() == expected[path.name.split(".")[0]]
        yield from map(json.loads, data.splitlines())

pairs = list(records("pair"))
for rev in ("e8bc525", "04ef1e2"):
    rows = [r for r in pairs if r["revision"].startswith(rev) and not r["returning"]]
    idle = [r for r in rows if r["mode"] == "idle"]
    chrome = [r for r in rows if r["mode"] == "chrome"]
    assert len(idle) == len(chrome) == 4 and all(r["success"] for r in rows)
    print(rev, "front, idle, Chrome MiB and first text ms",
          median(r["settled"]["pss_kib"]["front"] for r in idle) / 1024,
          *(median(sum(r["settled"]["pss_kib"].values()) for r in group) / 1024 for group in (idle, chrome)),
          median(r["starts"][0]["cold_ms"] for r in idle))
for plan in ("frames", "threshold"):
    sample = list(records(plan))
    for rev in sorted({r["sha"] for r in sample}):
        images = [[x for x in r["attachment_trials"]["default"] if x["detailed"]]
                  for r in sample if r["sha"] == rev]
        assert len(images) == 4 and all(len(group) == 12 for group in images)
        print(rev, "last frame MiB, growth MiB and image ms",
              *(median(group[-1][key] for group in images) / 1024 for key in ("front_kib", "front_growth_kib")),
              median(x["wall_ms"] for group in images for x in group))
PY
```

The two early fronts ended at 8.70 and 8.72 MiB. Relative to the start of the frame series that was **+0.40 MiB on Python and +7.82 MiB on Rust**. Python started higher. Initial Rust gave up most of its idle advantage after a detailed screenshot. The [later allocator change](../../round2-experiments.md#what-the-front-costs) used a 1 MiB glibc mapping threshold. Against the SDK the end values then measured 49.10 → 1.04 MiB and growth was 8.14 → 0.14 MiB. The [current measurements](../../release-measurements.md) include the returning worker after native and Chrome use. Compare within each study. The worker state and images can differ between studies.

## Live task evidence

The [sanitized player records](luna.csv) contain six live sessions and six fixed-call replays per run. Each live session had a fresh GPT-6 Luna Medium player. An installed controller accepted checked actions through the single Python tool and returned synthetic observations. It withheld the grade and expected results. Replays execute the already selected calls against the other build and cannot adapt. The host dispatcher supplied some corrections before execution. A policy allowlist and a separate grader reduce accidental shortcuts. A shared Unix account cannot enforce separation against arbitrary code.

`calls_ms` contains the duration of each executed tool call in order. `tool_ms` is their sum. `elapsed_ms` includes relay, waiting for peers, model time and verification. The six tasks overlap. Summing tool durations is useful for attributing work and does not measure wall time. A retry repeats the preceding code exactly. Errors count tool replies marked as errors. Later panels also counted replies containing timeout or recovery notices. A repeated dialog can appear in multiple replies. Empty cells predate those counters. Token usage, pure thinking time and per-task inference cost were unavailable. No paid API evaluation was run.

# Repeat dependency installation

We compared pnpm's default local virtual store with its [experimental global virtual store](https://pnpm.io/global-virtual-store) in disposable, trusted Git worktrees. Both used the same already populated content store. The second mode set `--config.virtual-store-type=global` on the install command. Neither changed the repository configuration. This tests an option available to either system.

## Results

Four paired rounds after one setup cohort per mode. The setup cohorts are recorded as trial −1 and included in the verification counts. Seconds and incremental MiB are medians in default / global order. Ratios are medians of paired default / global times. The total adds installation and verification times before taking the ratio. It excludes checkout, disk measurement, removal and network fetches.

| Project | Worktrees | Install s | Install speedup | Install CPU s | Added MiB | Install and test s | Total speedup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [T3 Code](../52563625894/24.04/install.jsonl) | 1 | 1.145 / 0.490 | 2.342× | 1.578 / 0.616 | 17.2 / 2.2 | 4.257 / 3.684 | 1.176× |
| [T3 Code](../52563625894/24.04/install.jsonl) | 4 | 3.946 / 1.091 | 3.566× | 7.098 / 3.076 | 68.6 / 8.9 | 10.215 / 6.920 | 1.403× |
| [Vue](../52565888403/24.04/install.jsonl) | 1 | 0.306 / 0.198 | 1.572× | 0.721 / 0.310 | 18.7 / 2.9 | 2.213 / 2.081 | 1.063× |
| [Vue](../52565888403/24.04/install.jsonl) | 4 | 1.220 / 0.479 | 2.595× | 3.043 / 1.330 | 74.9 / 11.5 | 8.994 / 7.910 | 1.117× |

- [T3 Code](https://github.com/imraghavojha/owndesk/actions/runs/52563625894) used the root and shared package dependency graph, Node 26.15.1 and pnpm 12.26.0. Each checkout ran 197 tests in five upstream TypeScript files. The 42 verification runs, including setup, yielded 8,274 passing test outcomes. Installs and tests were concurrent in the four-worktree case.
- [Vue](https://github.com/imraghavojha/owndesk/actions/runs/52565888403) used the full workspace, Node 26.15.1 and pnpm 12.29.0. Each checkout ran 166 tests in five upstream TypeScript files. All 6,972 test executions passed. Only the installs were concurrent here. Tests ran serially with unchanged thresholds after two failed attempts with concurrent tests.
- The warm global store reduced additional disk use by approximately 85–87%. This excludes its first population. In the setup runs the global install used **more** additional space than the default, 21.9 vs 17.2 MiB for T3 Code and 25.8 vs 18.7 MiB for Vue. No switch cleared 1.2× for every install-plus-test case.

## Failures and scope

[An initial tooling attempt](https://github.com/imraghavojha/owndesk/actions/runs/52563363422) failed to start the pnpm launcher from Python. The wrapper needed a shell. Both modes now use Bash. The first [parallel Vue run](https://github.com/imraghavojha/owndesk/actions/runs/52565398304) stopped during tests with the global store. The specific failure was lost during cleanup. After adding diagnostics, a [second run](https://github.com/imraghavojha/owndesk/actions/runs/52565652328) failed a 30 ms upstream performance assertion at 33 ms under the **default** store. [First partial results](../52565398304/24.04/install.jsonl) and [second partial results](../52565652328/24.04/install.jsonl) are excluded from the table. Serial verification succeeded on another worker. This does not establish the cause of the first failure.

## Reproduction and limits

In the [workflow](../.github/workflows/ci.yml) choose `dependencies` with concurrent verification, or `vue` with serial verification. The workflow pins project revisions and installs the package manager specified by each project. Only the initial content-store fill uses the network. The measured installations run without network access using `--offline --frozen-lockfile --ignore-scripts`. No claim is made for cold installs, lifecycle scripts or complete project test suites.

The harness checks a real dependency path, a clean tracked diff, test file coverage and a digest of the test names and statuses in every tree. It runs `du` over the store and all current worktrees together before and after installation, counting hard-linked files once. The [T3 Code runner](../52563625894/24.04/host.txt) and [Vue runner](../52565888403/24.04/host.txt) were separate Ubuntu 24.04 workers. The final line of each host file is initial content-store size in bytes.

Only consider shared writable stores for mutually trusted projects and users. Some tools depend on a local module layout. Run the same tests and builds in a fresh worktree before adopting a shared store.

## Python test environments

[Run 52569151126](https://github.com/imraghavojha/owndesk/actions/runs/52569151126) checked [one Flask revision](https://github.com/pallets/flask/tree/7ee9ceb71e868944a46e1ff00b506772a53a4f1d) with [pinned packages](test.lock) on [one Ubuntu 26.04 worker](../52569151126/26.04/host.txt) using CPython 3.11.14 and uv 0.9.28. This is an option available to either environment. Every checkout ran `tests/test_basic.py` twice. Each invocation had to import Flask from its own source directory and pass exactly 130 expected named tests with no skips. The [144 batches](../52569151126/26.04/python.jsonl) passed all 93,600 checks.

[The driver](python.py) rotated all six orderings of three strategies and measured one and four fresh source copies per batch. Default and clone both ran `uv venv` and `uv pip sync` in each tree. Clone requested `UV_LINK_MODE=clone`. Run used `uv run --isolated --no-project --with-requirements` for each test invocation, with no in-tree install. The checkout was on `PYTHONPATH` for all three strategies. Each filesystem held a primed cache. We primed the overlay by importing pytest once. This took 0.23–0.45 s and another 2.0–2.1 MiB. A local smoke trial identified a Werkzeug incompatibility before timing. Version 2.2.3 satisfied the Flask revision's constraints and passed the full module. A preliminary hosted run stopped on a Btrfs cleanup permission failure and was excluded.

Medians in seconds and MiB. Start measures time until the last first interpreter starts the test script. First measures elapsed time until every first test run finishes. Total covers both test runs, including setup. Jobs start the second as soon as their first succeeds. There is no barrier. CPU covers the test batch and verification. Peak is the individual systemd service's `memory.peak`, including the driver and copying the source trees. Added disk is the change in free space for all workers combined, after source copying and before cleanup. The network was off during measurement.

| Workers | Layout | Method | Start s | First s | Total s | CPU s | Disk MiB | Peak MiB |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | xfs | default | 0.048 | 0.689 | 1.052 | 1.05 | 5.0 | 60.1 |
| 1 | xfs | clone | 0.053 | 0.684 | 1.041 | 1.05 | 5.1 | 63.2 |
| 1 | xfs | run | 0.038 | 0.505 | 0.921 | 0.92 | 0.8 | 69.1 |
| 1 | btrfs | default | 0.053 | 0.689 | 1.044 | 1.04 | 5.1 | 62.5 |
| 1 | btrfs | clone | 0.053 | 0.688 | 1.041 | 1.05 | 5.5 | 65.6 |
| 1 | btrfs | run | 0.038 | 0.489 | 0.886 | 0.90 | 0.8 | 71.3 |
| 1 | btrfs-subvolume | default | 0.055 | 0.700 | 1.072 | 1.07 | 5.5 | 65.6 |
| 1 | btrfs-subvolume | clone | 0.055 | 0.682 | 1.033 | 1.05 | 5.5 | 65.5 |
| 1 | btrfs-subvolume | run | 0.038 | 0.475 | 0.857 | 0.86 | 0.8 | 71.2 |
| 1 | ext4 | default | 0.047 | 0.688 | 1.043 | 1.04 | 5.1 | 60.8 |
| 1 | ext4 | clone | 0.050 | 0.678 | 1.038 | 1.04 | 9.1 | 65.3 |
| 1 | ext4 | run | 0.038 | 0.505 | 0.911 | 0.92 | 0.8 | 69.8 |
| 4 | xfs | default | 0.087 | 1.057 | 1.604 | 6.31 | 20.0 | 212.0 |
| 4 | xfs | clone | 0.111 | 1.119 | 1.664 | 6.33 | 20.6 | 224.9 |
| 4 | xfs | run | 0.062 | 0.775 | 1.381 | 5.42 | 3.2 | 248.9 |
| 4 | btrfs | default | 0.112 | 1.114 | 1.647 | 6.30 | 20.4 | 234.1 |
| 4 | btrfs | clone | 0.129 | 1.148 | 1.692 | 6.32 | 21.7 | 244.2 |
| 4 | btrfs | run | 0.060 | 0.776 | 1.380 | 5.41 | 3.1 | 252.3 |
| 4 | btrfs-subvolume | default | 0.097 | 1.104 | 1.648 | 6.33 | 21.8 | 247.5 |
| 4 | btrfs-subvolume | clone | 0.098 | 1.115 | 1.670 | 6.36 | 21.8 | 240.0 |
| 4 | btrfs-subvolume | run | 0.060 | 0.780 | 1.384 | 5.47 | 3.1 | 254.2 |
| 4 | ext4 | default | 0.081 | 1.054 | 1.596 | 6.31 | 20.3 | 215.3 |
| 4 | ext4 | clone | 0.092 | 1.059 | 1.614 | 6.36 | 36.5 | 233.0 |
| 4 | ext4 | run | 0.062 | 0.775 | 1.384 | 5.40 | 3.1 | 249.7 |

At four workers, the overlay saved 26–30% to the first result across the group and 13–16% through both runs. It needed more peak memory, roughly 3 MiB of extra disk and the initial overlay. That timing includes the benefit of reusing compiled Python bytecode. We did not measure large projects, network installs or changing dependencies. With a separate Btrfs subvolume per worker, default installs no longer hardlinked pytest to the cache. Inode numbers are local to each subvolume.

Use the cached approach only for trusted, compatible dependency sets and tools that can run outside a project's managed environment. `--isolated` selects an independent Python context. It does not sandbox code or give each worker a private copy of the dependency files. Use the project's own installation when builds, editable packages, plugins or locked project environments need it.

[Native builds](build.md) compare two C and C++ releases in fresh worktrees. Cache hits depended on source paths and revision changes.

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

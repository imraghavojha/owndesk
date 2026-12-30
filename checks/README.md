# Four concurrent test suites

[Raw observations](outcomes.jsonl) for 75 Codex sessions on a shared Linux laptop with two physical cores and four logical CPUs. The real Codex CLI 0.180.0 talked to a local deterministic fixture in workspace-write mode. This measures execution and tool output without model inference. These tests exercise public repos with deliberately broken and clean starting points. They do not measure autonomous fixes.

Each session checked Flask, pytest, and two Django revisions. In each group of five sessions the four test commands were identical. The five execution strategies rotated across positions. Five groups had all tests green, five had suites 1 and 3 fail, and five had suites 2 and 4 fail. The 300 suite exit codes matched the requested pattern. Each intended failure had to leave the failing test name in the text returned to the client. Independent timestamps measured overlapping tests. Each group also had to return the expected overall status, and `agent-check` had to label every result.

| Method | Sessions | Tool requests | Bytes returned | Wall s total | CPU s total | Median peak MiB | Median tool ms | Concurrent suites |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| t3os | 15 | 60 | 337360 | 128.883 | 231.243 | 206.1 | 5404.5 | 4 |
| shell | 15 | 60 | 337360 | 126.188 | 240.081 | 209 | 5309.4 | 4 |
| batch | 15 | 15 | 332660 | 117.164 | 235 | 170 | 5347.4 | 4 |
| check2 | 15 | 15 | 75820 | 156.406 | 186.163 | 126.9 | 6201.9 | 2 |
| check4 | 15 | 15 | 75820 | 117.597 | 221.247 | 175.5 | 5058.4 | 4 |

- `t3os` sends four requests in one model response with the upstream hook and shell snapshot setting. `shell` sends those requests with stock Codex settings. Both launched all four concurrently.
- `batch` runs a Bash loop in one request, starts four jobs and waits for all statuses. It returns full logs. It had the lowest total wall time.
- `check2` and `check4` call [agent-check](https://github.com/imraghavojha/owndesk/blob/e2beecab4028a767a55c68f8eeecdc3fac4b303e/bin/agent-check) once with the specified limit. Successful output is suppressed. Failures return exit status and up to 4 KiB of log each. This saved 77.5% of bytes compared with the four native requests. It can discard earlier diagnostics. **This only suits checks with meaningful exit codes.**
- Four workers saved 8.8% total time against `t3os`. Two workers saved 19.5% CPU and reduced the median peak from 206 to 127 MiB but were slower. Use available capacity and other agents' needs to choose a limit.

Wall includes client launch and exit. CPU is the dedicated cgroup delta. Peak includes the driver, client and test descendants. Tool time starts when the fixture sends its requests and ends when the client returns to it. Bytes include the client's text envelope. The package environments and source files were prepared before timing. Earlier exploratory runs established the test setup. The physical host also ran the orchestration session. Avoid drawing conclusions from small timing differences.

## Reproduce

From [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a) use `pallets__flask-5014`, `pytest-dev__pytest-10051`, `django__django-16819` and `django__django-16901`. Next to this script, create a directory per instance ID. In each directory put the test patch in `tests.diff`, a local checkout of the specified base commit in `repo`, its hash under `base_commit` in `case.json`, and the two lists of test names under `FAIL_TO_PASS` and `PASS_TO_PASS` in `evaluation.json`. Use decoded arrays. No reference solution is needed.

Create CPython 3.11.14 environments at `env/flask`, `env/pytest` and `env/django` from the adjacent dependency pins. Use a disposable checkout of the linked OwnDesk revision. Set `T3` to an absolute path to T3 OS v0.0.8 and `checks` to the absolute path of this evidence directory. Test code runs with access to its workspace. Use a disposable environment without credentials.

```sh
python3 -B "$checks/checks.py" init
jq -r '[.arm,.mask] | @tsv' "$checks/outcomes.jsonl" |
while read -r arm mask; do
  systemd-run --user --scope --quiet -- python3 -B "$checks/checks.py" "$arm" "$mask" </dev/null || exit 1
done
```

## Check independent contributions together

[Replay eight upstream changes](integration.sh) to the T3 OS doctor, update command and desktop client, all starting at [the same commit](https://github.com/pingdotgg/t3os/commit/6d44d36a1740f80d694da95fbcb7c09fc533113d). Four workers commit, four only stage. The receiver has unrelated local edits and a staged file. The timer starts with the edits ready. It includes exporting the eight patches, checking the combined diff and running the three affected test modules on that combination.

| Handoff from the eight workers | First pair, s | Second pair, s |
| --- | ---: | ---: |
| Each worker also verifies a clean patch and reruns its module | 31.349 | 25.742 |
| Workers export directly, receiver verifies once | 5.693 | 7.106 |

The [raw observations](integration.jsonl) are in execution order. Both orders used two check slots on a shared two-core Linux laptop with Git 2.43.0, Bash 5 and Python 3.12.3. The 91 final tests passed. Each output matched the [upstream diff](https://github.com/pingdotgg/t3os/compare/6d44d36a1740f80d694da95fbcb7c09fc533113d...c868558d1020a46bc60aa2462bd372739df70f60) byte for byte, all 17,374 bytes. The receiver's own work stayed in place. Applying the final patch in an independent clone produced tree `394633f2acc1e54453952bfebc652b8fd37c4581`. Use the two pairs to estimate duplicate check costs on this workload. They exclude authoring, iteration, model time and the independent application check. Keep individual verification when patches must stand alone.

[An interaction test](interaction.sh) shows why the combined test still matters. Three local edits to [json.lua](https://github.com/rxi/json.lua/tree/dbf4b2dd2eb7c23be2773c89eb059dadd6436f94) add a null value, a fast path for empty tables and exact integer output. In the Codex CLI 0.180.0 workspace-write sandbox each change passed the 14 existing tests plus its own new test. Git accepted all three together, but the fast path encoded the null value as an empty array. The combined check reported `[[]]` instead of `[null]` and emitted no patch. After excluding the null value from the fast path, the 1,582-byte patch applied in a fresh clone and passed all 17 tests. The deliberately interacting changes test failure handling. Their frequency in production is unknown.

Run from a checkout of this evidence revision with [the tested tools](https://github.com/imraghavojha/owndesk/tree/1b875716e19a6e9ed6373f38653355dbc3c5e071) on Linux. Use a complete T3 OS clone. The second case also needs Lua 5.4 and Codex CLI with its Linux sandbox.

```sh
bash checks/integration.sh /path/to/owndesk/bin /path/to/t3os 2
git clone https://github.com/rxi/json.lua
git -C json.lua checkout --detach dbf4b2dd2eb7c23be2773c89eb059dadd6436f94
bash checks/interaction.sh /path/to/owndesk/bin json.lua
```

## Stop queued checks during iteration

[This run](stop.jsonl) used the [shipped agent-check](https://github.com/imraghavojha/owndesk/blob/7de06a7c363dd683772002809a399daf26cdb28c/bin/agent-check) on the same four suites. Run [stop.py](stop.py) after the setup above with the directory of generated commands and the path to that executable.

```sh
python3 -B "$checks/stop.py" "$checks/comparisons" /path/to/owndesk/bin/agent-check
```

Each pair ran the same commands with two slots. Every suite failed once in each queue position. The driver also ran an all-pass control with each order. It rotated method order, checked the status and name of each intended failure, and required results for every started suite. All 64 groups met those checks. Neither method stopped a running suite.

| Failing position | Pairs | Suites launched, default / -x | Elapsed seconds, default / -x | CPU seconds, default / -x |
| --- | ---: | ---: | ---: | ---: |
| First or second | 8 | 32 / 20 | 42.22 / 29.11 | 73.71 / 47.42 |
| Third or fourth | 8 | 32 / 32 | 41.71 / 42.17 | 73.61 / 76.82 |
| All pass | 16 | 64 / 64 | 81.20 / 88.46 | 144.72 / 151.42 |

Totals include command startup and exclude the agent client. CPU comes from the driver's child resource usage. This was a shared two-core laptop. The changed timings on all-pass controls with identical work illustrate the noise. The reliable saving here is skipping queued processes when a likely failure runs first. The default is useful for collecting every failure in one pass.

## Confirm that the tests import the change

[One Flask case](imports.sh) exercises a package stored under `src/` with a regression that reverses the order of messages. It uses Flask commit `7ee9ceb71e868944a46e1ff00b506772a53a4f1d`, its existing `test_flashes` and the fixtures from the setup above. Run against [these tools](https://github.com/imraghavojha/owndesk/tree/37e322d9dc0ca0d213672853370e6f24d93e1155).

```sh
bash "$checks/imports.sh" /path/to/owndesk/bin/agent-check "$checks/comparisons"
```

In the first case an absolute `PYTHONPATH` pointed to the agent's unstaged correction while it tested a broken staged version. In the second, another checkout of the original package was on that path. The test passed against the wrong code both times, and the tool exported both broken patches. The Git trees were correct. Importing from the test checkout with `PYTHONPATH=src python -m pytest` inside the check rejected both changes and withheld both patches. A corrected patch passed again after applying it to another clone.

This is a choice of test command for a Python source layout. OwnDesk does not change search paths globally.

## Send a patch to another machine

[OwnDesk d52f214](https://github.com/imraghavojha/owndesk/tree/d52f21425301be4bb507e6880d2a121da0bba80b) accepts a patch on standard input with `agent-check --combine - -- 'check'`. The receiving end needs a clean base commit. Its index and working directory can be dirty. This removes an upload path and its cleanup from a remote check.

[This test](stream.sh) ran OpenSSH in inetd mode over a private pipe with connection reuse on a Linux laptop. It opens no network port. The receiving clone had unrelated staged and unstaged work. We compared uploading a file with SCP and removing it on exit, reading stdin directly, and reopening a pipe as `/dev/stdin`. Every order ran once with the [Vite+ regression fix](https://github.com/pingdotgg/t3os/commit/ef47bd50154a4e56a5189a71fbbe90059a343e8f) and once with just its failing test. Run as a normal user with OpenSSH server installed, a local T3 OS clone containing that commit, and OwnDesk's bin directory.

```sh
bash checks/stream.sh /path/to/owndesk/bin /path/to/t3os
```

[All 18 valid patches](stream.jsonl) returned the identical 3,172 bytes. All 18 incomplete patches returned status 1 and zero patch bytes. The receiving edits survived every test. Medians were 281 ms with a copy, 269 ms with stdin, and 265 ms reopening the pipe. These are local measurements. Network delay was absent. Opening `/dev/stdin` as a path can fail on connected sockets, while `-` lets Git read the existing descriptor directly.

## Check a patch on an offline worker

Git can use the local hostname to infer an email address when writing a reflog. A short hostname missing from the hosts file can then block on DNS. [OwnDesk 06cfbc6](https://github.com/imraghavojha/owndesk/commit/06cfbc6d043361b35fce549a558cebc87a587e1e) skips those logs only for the initial clone and checkout that it will discard. It supplies no identity and leaves commands inside the check free to use their normal settings. The initial clone and checkout have no reflog entries in the temporary repo.

[Run 52678258452](https://github.com/imraghavojha/owndesk/actions/runs/52678258452) built [two Ubuntu containers](../boot/identity.sh) with networking off. An unprivileged local UDP socket counted DNS requests without replying. The resolver used one attempt with a one-second timeout. We simulated a missing hostname and repeated the same checks with an email configured. Each median covers three rounds of each of `--patch`, `--files` and streamed `--combine`. The [driver](../boot/identity.py) runs the Vite+ regression test and compares every byte of the resulting patch with Git's original diff.

| Userland and Git | Email configured | Median before | Median after | DNS packets per check |
| --- | --- | ---: | ---: | ---: |
| [Ubuntu 24.04, Git 2.43](../52678258452/24.04/identity.jsonl) | No | 2.212 s | 0.214 s | 4 → 0 |
| Ubuntu 24.04, Git 2.43 | Yes | 0.215 s | 0.212 s | 0 → 0 |
| [Ubuntu 26.04, Git 2.53](../52678258452/26.04/identity.jsonl) | No | 2.231 s | 0.227 s | 4 → 0 |
| Ubuntu 26.04, Git 2.53 | Yes | 0.228 s | 0.228 s | 0 → 0 |

All 72 checks produced the same SHA-256. The time saving depends on the resolver. Expect little or no effect when the hostname resolves promptly or the worker already has a Git identity.

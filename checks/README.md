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

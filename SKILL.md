---
name: verify-git-patch
description: Test selected Git changes on a clean checkout, combine patches from several agents or run independent checks together on Linux.
---

Use the executables in the `bin` directory next to this file. Resolve their paths from the skill directory and run them in the project.

For a patch handoff, name the changed files, including new tests. Use the project's test command and make sure it loads the copy under test. For example, from a Python project with sources in `src`, set `check` to the absolute path of `bin/agent-check` and run

```sh
"$check" --files src/api.py tests/test_api.py -- -v \
  'PYTHONPATH=src python -m pytest -q tests/test_api.py' > change.patch
```

This verifies the selected patch against HEAD in a temporary checkout, tests it and prints the patch on success. The original files and index stay in place. `-v` shows the last 4 KiB of each successful check on stderr.

To check patches based on the same HEAD together, use `"$check" --combine a.patch b.patch -- 'make test' > combined.patch`. Review inputs before running their code.

For independent checks, use `"$check" 'make lint' 'make test'`. Use `-j 1` for heavy builds on a shared host. Use the shell directly for full logs or interactive commands.

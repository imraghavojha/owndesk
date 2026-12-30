#!/usr/bin/env bash
# Pass the shipped agent-check and the existing comparison fixtures from checks.py init.
set -euo pipefail
check=$(realpath -e -- "$1")
fixtures=$(realpath -e -- "$2")
export PATH="$fixtures/../env/flask/bin:$PATH"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
git -c advice.detachedHead=false clone -q --shared "$fixtures/case0-0" "$d/work"
cd "$d/work"
test "$(git rev-parse HEAD)" = 7ee9ceb71e868944a46e1ff00b506772a53a4f1d
source=src/flask/helpers.py
suite='python -m pytest -q -p no:cacheprovider tests/test_basic.py::test_flashes'
sed -i 's/flashes.append((category, message))/flashes.insert(0, (category, message))/' "$source"
git add "$source"
# The first agent fixed the bug locally after staging the original change.
git restore --source HEAD --worktree -- "$source"
export PYTHONPATH="$PWD/src"
git diff --cached --binary > "$d/bad"
test -s "$d/bad"
"$check" --patch HEAD "$suite" > "$d/stale"
cmp "$d/bad" "$d/stale"
echo "Inherited source path accepted a broken staged change."
rc=0
"$check" --patch HEAD "PYTHONPATH=src $suite" > "$d/local" 2> "$d/errors" || rc=$?
test "$rc" = 1 && test ! -s "$d/local" || exit 1
grep -F -m1 test_flashes "$d/errors"
# A second agent has the original checkout on its Python search path.
git restore --worktree -- "$source"
export PYTHONPATH="$fixtures/case0-0/src"
"$check" --files "$source" -- "$suite" > "$d/stale"
cmp "$d/bad" "$d/stale"
rc=0
"$check" --files "$source" -- "PYTHONPATH=src $suite" > "$d/local" 2> "$d/errors" || rc=$?
test "$rc" = 1 && test ! -s "$d/local" || exit 1
grep -F -m1 test_flashes "$d/errors"
sed -i 's/flashes.insert(0, (category, message))/flashes.insert(len(flashes), (category, message))/' "$source"
"$check" --files "$source" -- "PYTHONPATH=src $suite" > "$d/good"
test -s "$d/good"
git -c advice.detachedHead=false clone -q --shared "$fixtures/case0-0" "$d/review"
cd "$d/review"
git apply --index "$d/good"
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/test_basic.py::test_flashes

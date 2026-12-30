#!/usr/bin/env bash
set -euo pipefail
check=$(realpath "$(dirname "$0")/../bin/agent-check")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir logs
export TMPDIR=$work/logs

# The reader needs another job to run. A serial implementation would hang.
mkfifo ready
out=$(timeout 10 "$check" -j 2 'grep -qx ready ready' 'echo ready >ready')
[[ $(sort <<<"$out") == $'PASS 1\nPASS 2' ]]

# Preserve the exit status even if a later pipeline stage or a later check succeeds.
if out=$("$check" -j 1 'false | cat' 'printf "%08000d" 0; echo diagnostic >&2; exit 7' \
      'echo successful-output; touch finished'); then
    exit 1
else
    [[ $? == 1 ]]
fi
[[ -e finished && $out == *'FAIL 1 (exit 1,'* && $out == *'FAIL 2 (exit 7,'* ]]
[[ $out == *diagnostic* && $out == *'PASS 3'* && $out != *successful-output* ]]
(( ${#out} < 4500 ))
# Only failed checks with truncated previews leave a file.
log=$(sed -n 's/^Full log //p' <<<"$out")
[[ $log == "$TMPDIR/"*/2 && $(stat -c %a "${log%/*}") == 700 ]]
cmp "$log" <(printf "%08000d" 0; echo diagnostic)
rm "$log"
rmdir "${log%/*}"

# A killed process must not hide a different failure or a successful check.
if out=$("$check" -j 3 'exit 1' 'kill -TERM $$' 'kill -KILL $$' 'echo ready' 2>/dev/null); then
    exit 1
fi
[[ $out == *'FAIL 1 (exit 1,'* && $out == *'FAIL 2 (exit 143,'* ]]
[[ $out == *'FAIL 3 (exit 137,'* && $out == *'PASS 4'* ]]
[[ -z $(ls -A logs) ]]
echo "PASS independent commands overlap, all failures are reported and output is bounded"

# Local checks can see files that will never reach a reviewer.
git init -q project
cd project
echo 'echo old' > build
git add build
git -c user.name=test -c user.email=test@localhost commit -qm base
git clone -q . ../receiver
base=$(git rev-parse HEAD)
echo 'bash helper' > build
git add build
git -c user.name=test -c user.email=test@localhost commit -qm change
echo 'echo new' > helper
"$check" 'bash build'
if "$check" --patch "$base" 'bash build' > ../change 2>../errors; then exit 1; fi
grep -q "helper" ../errors
[[ ! -s ../change ]]
git add helper
echo 'exit 7' > helper
printf 'binary\0data' > example
git add example
tree=$(git write-tree)
"$check" --patch "$base" 'bash build | grep -qx new' 'git diff --cached --check' > ../change
[[ $(cat helper) == 'exit 7' ]]
git -C ../receiver apply --index ../change
[[ $(git -C ../receiver write-tree) == "$tree" ]]
echo "PASS checked patches include staged and committed files and exclude unstaged edits"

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

# Only shorten OpenBLAS waits for parallel checks without an explicit policy.
unset OPENBLAS_THREAD_TIMEOUT
"$check" -j 2 'printenv OPENBLAS_THREAD_TIMEOUT | grep -qx 12' true
OPENBLAS_THREAD_TIMEOUT=21 "$check" -j 2 true 'printenv OPENBLAS_THREAD_TIMEOUT | grep -qx 21'
"$check" -j 1 true '! printenv OPENBLAS_THREAD_TIMEOUT'
"$check" -j 2 '! printenv OPENBLAS_THREAD_TIMEOUT'

# Preserve the exit status even if a later pipeline stage or a later check succeeds.
if out=$("$check" -j 1 'false | cat' 'printf "%08000d" 0; echo diagnostic >&2; exit 7' \
      'echo successful-output; touch finished'); then
    exit 1
else
    [[ $? == 1 ]]
fi
[[ -e finished && $out == *'FAIL 1 (exit 1,'* && $out == *'FAIL 2 (exit 7,'* ]]
[[ $out == *diagnostic* && $out == *'PASS 3'* && $out != *successful-output* ]]
(( ${#out} < 4300 ))

# A killed process must not hide a different failure or a successful check.
if out=$("$check" -j 3 'exit 1' 'kill -TERM $$' 'kill -KILL $$' 'echo ready' 2>/dev/null); then
    exit 1
fi
[[ $out == *'FAIL 1 (exit 1,'* && $out == *'FAIL 2 (exit 143,'* ]]
[[ $out == *'FAIL 3 (exit 137,'* && $out == *'PASS 4'* ]]
[[ -z $(ls -A logs) ]]
echo "PASS independent commands overlap, all failures are reported and output is bounded"

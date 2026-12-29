#!/usr/bin/env bash
# Fresh instance, no login or agent credentials. Test the client's own sandbox in the workspace.
set -euo pipefail
cd "$HOME"
test ! -e .codex
test "$(id -u)" != 0
CODEX_NON_INTERACTIVE=1 CODEX_RELEASE=0.180.0 sh runner/install.sh </dev/null
export PATH="$HOME/.local/bin:$PATH"
codex --version | grep -F 0.180.0
bwrap --version
cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns
cd source
# shellcheck disable=SC2016 # Arguments belong to the child shell.
check=(codex sandbox -c 'sandbox_mode="workspace-write"' -- bash -ec '
    test ! -w .git
    (echo outside > ../outside) 2>/dev/null && exit 7
    echo "$1" > entry
    test "$(cat entry)" = "$1"
    agent-check "test -s zlib.h" "git fsck --no-progress"' --)
"${check[@]}" base
test ! -e ../outside
owndesk --copy ../worker "${check[@]}" private
owndesk --copy ../worker cat entry | grep -Fx private
# shellcheck disable=SC2016 # Run the build and check inside the copy.
owndesk --copy ../worker bash -ec '
    sed -i "s/insufficient memory/private diagnostic/" zutil.c
    make -sj2 test test64 > test.log
    test "$(grep -c "test OK" test.log)" = 3
    git add -- zutil.c
'
head=$(git rev-parse HEAD)
owndesk --copy ../worker git diff --cached --binary "$head" > ../private.patch
test "$(grep -c "^diff --git" ../private.patch)" = 1
grep -q "^+.*private diagnostic" ../private.patch
git apply --check ../private.patch
grep -q 'insufficient memory' zutil.c
echo private_verified
grep -Fx base entry
test ! -e ../outside
echo untouched

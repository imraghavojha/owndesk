#!/usr/bin/env bash
# Replay eight real changes from a common starting checkout.
set -euo pipefail
PATH="$(realpath -e -- "$1"):$PATH"
export PATH
src=$(realpath -e -- "$2")
jobs=${3:-2}
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
export d
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=advice.detachedHEAD GIT_CONFIG_VALUE_0=false
git clone --quiet --no-hardlinks "$src" "$d/base"
cd "$d/base"
git checkout -q --detach 6d44d36a1740f80d694da95fbcb7c09fc533113d
end=c868558d1020a46bc60aa2462bd372739df70f60
base=$(git rev-parse HEAD)
export base
git diff --binary "$base" "$end" > "$d/expected"
i=0
for c in $(git rev-list --reverse "$base..$end"); do
    owndesk --copy "$d/$i" bash -eo pipefail -c '
        git update-index --refresh
        git diff --binary "$1^" "$1" | git apply --index
    ' _ "$c"
    if (( i%2 )); then
        git -C "$d/$i/repo" -c user.name=test -c user.email=test@localhost commit -qm replay
    fi
    ((++i))
done
[[ $i == 8 ]]
export PYTHONDONTWRITEBYTECODE=1
(cd tests; python3 -m unittest test_doctor test_t3os test_desktop_mcp)
# Verify that the receiving checkout may already contain staged and local work.
echo "owner" > draft
git add draft
echo local >> draft
index=$(git write-tree)
integration() (
    export mode=$1
    seq 0 7 | xargs -P "$jobs" -n1 bash -ec '
        cd "$d/$1/repo"
        if [[ $mode == separate ]]; then
            m=test_doctor
            if (( $1 >= 4 )); then m=test_t3os; fi
            if (( $1 == 7 )); then m=test_desktop_mcp; fi
            agent-check --patch "$base" -j 1 "git diff --cached --check" "cd tests && python3 -m unittest $m"
        else
            git diff --cached --binary "$base"
        fi > "$d/$1.patch"
    ' _
    agent-check --combine "$d"/{0..7}.patch -- -j "$jobs" \
        'git diff --cached --check' \
        'cd tests && python3 -m unittest test_doctor' \
        'cd tests && python3 -m unittest test_t3os' \
        'cd tests && python3 -m unittest test_desktop_mcp' > "$d/result"
)
for mode in separate batch batch separate; do
    begin=$(date +%s%3N)
    integration "$mode"
    finish=$(date +%s%3N)
    cmp "$d/expected" "$d/result"
    [[ $(git write-tree) == "$index" && $(tail -1 draft) == local ]]
    printf '{"mode":"%s","ms":%d,"jobs":%d,"changes":8,"bytes":%d}\n' "$mode" "$((finish-begin))" "$jobs" "$(wc -c < "$d/result")"
done
git clone -q --shared . "$d/receive"
git -C "$d/receive" apply --index "$d/result"
test "$(git -C "$d/receive" write-tree)" = "$(git rev-parse "$end^{tree}")"

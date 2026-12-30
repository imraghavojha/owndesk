#!/usr/bin/env bash
set -euo pipefail
desk=("$(realpath "$(dirname "$0")/../bin/owndesk")" "$@")
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
cd "$d"
git init -q "prepared repo"
cd "prepared repo"
printf 'blue\n' > colour
echo old > remove
printf 'before\n' > generated
echo cache/ > .gitignore
mkdir src tests docs
echo start > src/item
echo check > tests/test
echo extra > docs/readme
git add -A
git -c user.name=test -c user.email=test@localhost commit -qm initial
printf 'built\n' > generated
original=$(git rev-parse HEAD)
mkdir cache
if [[ ${1:-} == --copy ]]; then
    ln -s ../colour cache/link
else
    ln -s "$PWD/colour" cache/link
fi
echo prepared > cache/deps

if [[ ${1:-} == --copy ]]; then
    # A fresh repo has no shared worktree settings yet.
    desk_bin=${desk[0]}
    # The snapshot starts at the owner's current files, even for unstaged edits.
    echo private > src/local
    "$desk_bin" --snapshot "../task files" generated src
    (
        cd "../task files"
        [[ $(git ls-files) == $'generated\nsrc/item' && -z $(git status --porcelain) ]]
        [[ $(cat generated) == built && ! -e src/local && ! -e colour && -z $(git remote) ]]
        echo fix >> generated
        "${desk_bin%/*}/agent-check" --files generated -- 'grep -qx fix generated' > ../task.patch
    )
    git apply --check ../task.patch
    [[ $(cat generated) == built && $(git rev-parse HEAD) == "$original" ]]
    git diff --quiet --cached
    if "$desk_bin" --snapshot ../task2 src missing; then exit 1; fi
    [[ ! -e ../task2 ]]
    "$desk_bin" --worktree "../one job" src tests &
    first=$!
    "$desk_bin" --worktree ../two docs
    wait "$first"
    (
        cd "../one job"
        [[ -e src/item && -e tests/test && ! -e docs && ! -e cache ]]
        [[ $(cat generated) == before && -z $(git status --short) ]]
        echo fix > src/item
        [[ $(git diff --name-only) == src/item ]]
        if "$desk_bin" --worktree ../third 'src/*'; then exit 1; fi
        "$desk_bin" --worktree ../third src
    )
    [[ -e ../two/docs/readme && ! -e ../two/src && $(cat ../third/src/item) == start ]]
    [[ $(cat src/item) == start && $(cat generated) == built ]]
fi

edit() {
    # shellcheck disable=SC2016 # $1 belongs to the child shell.
    GIT_INDEX_FILE="$PWD/.git/index" "${desk[@]}" "../$1" bash -euc '
        test "$(cat cache/deps)" = prepared
        echo "$1" > "$TMPDIR/result"
        echo "$1" > colour
        test "$(cat cache/link)" = "$1"
        echo "$1" > cache/deps
        rm remove
        printf "hello\0%s" "$1" > new
        git add -- colour new remove
        git diff --cached --binary
        git -c user.name=test -c user.email=test@localhost commit -qm "$1"
    ' -- "$1" > "../$1.patch"
}
edit red &
a=$!
edit green &
b=$!
wait "$a"
wait "$b"

for colour in red green; do
    [[ $(cat "../$colour/tmp/result") == "$colour" ]]
    [[ $("${desk[@]}" "../$colour" cat cache/deps) == "$colour" ]]
    [[ $("${desk[@]}" "../$colour" cat colour) == "$colour" ]]
    git apply --check "../$colour.patch"
    cmp "../$colour.patch" <("${desk[@]}" "../$colour" git diff --cached --binary "$original")
done
[[ -e remove && ! -e new && $(cat colour) == blue && $(cat cache/deps) == prepared ]]
[[ $(git diff --name-only HEAD) == generated && $(cat generated) == built ]]
if "${desk[@]}" ../red bash -c 'exit 7'; then exit 1; else [[ $? == 7 ]]; fi
if [[ ${1:-} == --copy ]]; then
    # A detached helper can briefly inherit the lock.
    "${desk[@]}" ../red bash -c 'sleep .2 </dev/null >/dev/null 2>&1 &'
    "${desk[@]}" ../red true
fi
if flock ../red "${desk[@]}" ../red true; then exit 1; fi
if "${desk[@]}" unsafe true || "${desk[@]}" .. true; then exit 1; fi
# A user service launched inside the view would run outside it.
if [[ ${1:-} != --copy ]] && "${desk[@]}" ../red owndesk-job start nested -- true; then exit 1; fi
git -c user.name=test -c user.email=test@localhost commit --allow-empty -qm moved
if "${desk[@]}" ../red true; then exit 1; fi
echo "PASS separate edits, absolute paths, reuse, binary patches, exit status and base checks"

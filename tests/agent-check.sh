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

# Success summaries are opt-in and bounded, including output on stderr.
out=$("$check" -v 'echo hidden; printf "%08000d" 0; echo summary >&2')
[[ $out == PASS*summary && $out != *hidden* && ${#out} -lt 4200 ]]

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

# Once a failure is known, -x skips the queue and still collects both started checks.
if out=$("$check" -j 2 -x 'exit 7' 'exit 8' 'touch queued'); then exit 1; fi
[[ $out == *'FAIL 1 (exit 7,'* && $out == *'FAIL 2 (exit 8,'* ]]
[[ $out == *'SKIP 1 queued'* && ! -e queued ]]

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
git clone -q --depth 1 "file://$PWD" ../receiver
base=$(git rev-parse HEAD)
echo 'bash helper' > build
git add build
git -c user.name=test -c user.email=test@localhost commit -qm change
echo 'echo new' > helper
"$check" 'bash build'
if "$check" --patch "$base" -x -j 1 'bash build' true > ../change 2>../errors; then exit 1; fi
grep -q 'SKIP 1 queued' ../errors
grep -q "helper" ../errors
[[ ! -s ../change ]]
git add helper
echo 'exit 7' > helper
printf 'binary\0data' > example
git add example
tree=$(git write-tree)
"$check" --patch "$base" -v 'bash build | grep -qx new && echo verified' 'git diff --cached --check' > ../change 2>../summary
grep -Fxq verified ../summary
if grep -aFq verified ../change; then exit 1; fi
[[ $(cat helper) == 'exit 7' ]]
# A depth-one CI checkout can have a detached HEAD and no named refs.
branch=$(git -C ../receiver branch --show-current)
git -C ../receiver checkout -q --detach
git -C ../receiver branch -qD "$branch"
git -C ../receiver remote remove origin
git -C ../receiver apply --index ../change
[[ $(git -C ../receiver write-tree) == "$tree" ]]
(cd ../receiver && "$check" --patch HEAD 'bash build | grep -qx new' \
    'test -s .git/objects/info/alternates && git rev-parse --is-shallow-repository | grep -qx true' \
    'git for-each-ref | cmp - /dev/null && git count-objects -v | grep -qx "in-pack: 0"') > ../shallow
cmp ../change ../shallow
echo "PASS checked patches include staged and committed files and exclude unstaged edits"

# Gather separate edits without including the receiver's work in progress.
cd ../receiver
git -c user.name=test -c user.email=test@localhost commit -qm received
mkdir sub
git config diff.relative true
echo 'echo alpha' > build
git diff --binary > ../one.patch
echo 'echo conflict' > build
git diff --binary > ../other.patch
echo 'echo beta' > helper
git diff --binary -- helper > ../two.patch
git add build
before=$(git write-tree)
echo local > helper
(cd sub && "$check" --combine ../../one.patch ../../two.patch -- 'bash build | grep -qx alpha && bash helper | grep -qx beta') > ../combined
"$check" --combine - -- 'bash build | grep -qx alpha && bash helper | grep -qx beta' < ../combined > ../streamed
cmp ../combined ../streamed
[[ $(git write-tree) == "$before" && $(cat helper) == local && $(cat build) == 'echo conflict' ]]
if "$check" --combine ../one.patch ../other.patch -- true > ../failed 2>../error; then exit 1; fi
[[ ! -s ../failed ]]
grep -q build ../error
if "$check" --combine ../one.patch ../two.patch -- 'cmp build helper' > ../failed 2>../error; then exit 1; fi
[[ ! -s ../failed ]]
git clone -q . ../final
git -C ../final apply --index ../combined
[[ $(bash ../final/build) == alpha && $(bash ../final/helper) == beta ]]
echo "PASS combined checks exclude local edits and withhold conflicting or failing patches"

# An agent may be allowed to edit files but not its repository's Git index.
printf 'new\0file' > 'sub/new data'
rm helper
(cd sub && "$check" --files 'new data' ../helper -- 'test ! -e helper && test -f "sub/new data"') > ../selected
[[ $(git write-tree) == "$before" && ! -e helper ]]
git diff --cached --quiet -- 'sub/new data'
if "$check" --files sub -- true > ../failed 2>../error; then exit 1; fi
[[ ! -s ../failed ]]
git clone -q . ../selected-receiver
git -C ../selected-receiver apply --index ../selected
cmp 'sub/new data' '../selected-receiver/sub/new data'
[[ ! -e ../selected-receiver/helper && $(cat ../selected-receiver/build) == 'bash helper' ]]
echo "PASS selected working files include additions and deletions without staging in the source"

cd ../selected-receiver
git -c user.name=test -c user.email=test@localhost commit -qm selected
mkdir include other
echo required > include/lib
echo elsewhere > other/data
git add include other
git -c user.name=test -c user.email=test@localhost commit -qm dependencies
echo changed > 'sub/new data'
mkdir docs
echo extra > docs/report
"$check" --scope sub --scope include --files 'sub/new data' docs/report -- \
    'test ! -e other && grep -qx required include/lib && grep -qx changed "sub/new data"' > ../scoped
"$check" --files 'sub/new data' docs/report -- 'grep -qx elsewhere other/data' > ../full
cmp ../scoped ../full
echo "PASS scoped and full checks return the same patch"

git sparse-checkout set --cone sub include
[[ ! -e other/data ]]
if "$check" --files 'sub/new data' other/data -- true > ../failed 2>../error; then exit 1; fi
[[ ! -s ../failed ]]
grep -Fxq 'S other/data' ../error
rm include/lib
"$check" --files include/lib -- 'test ! -e include/lib && test -f other/data' > ../removed
grep -Fxq 'deleted file mode 100644' ../removed
echo "PASS omitted files stay in the patch base and real deletions work"

rm -r sub
if "$check" --files sub 'sub/new data' -- true > ../failed 2>../error; then exit 1; fi
[[ ! -s ../failed ]]
grep -Fq 'sub/new data' ../error

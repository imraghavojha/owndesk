#!/usr/bin/env bash
# Three individually passing changes with one incompatible interaction.
set -euo pipefail
PATH="$(realpath -e -- "$1"):$PATH"
export PATH
d=$(mktemp -d);trap 'rm -rf -- "$d"' EXIT
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=advice.detachedHEAD GIT_CONFIG_VALUE_0=false
cd -- "$2"
test "$(git rev-parse HEAD)" = dbf4b2dd2eb7c23be2773c89eb059dadd6436f94
upstream='cd test && result=$(lua5.4 test.lua) && echo "$result" && [[ $(grep -c "^\[pass\]" <<< "$result") == 14 && "$result" != *"[fail]"* ]]'
for key in null fast int; do
 git clone -q --shared . "$d/$key"
 (
 cd "$d/$key"
 case $key in
   null)
     sed -i '/^local json = /a json.null = {}
/^local function encode_table(val, stack)/a\  if val == json.null then return "null" end' json.lua
     echo 'local json = dofile("json.lua");local actual=json.encode({json.null});assert(actual == "[null]",actual)' > test/null.lua;;
   fast)
     sed -i '/^encode = function(val, stack)/a\  if type(val) == "table" and next(val) == nil then return "[]" end' json.lua
     echo 'assert(dofile("json.lua").encode({})=="[]")' > test/fast.lua;;
   int)
     sed -i '/^local function encode_number(val)/a\  if math.type and math.type(val) == "integer" then return tostring(val) end' json.lua
     echo 'assert(dofile("json.lua").encode(9007199254740993)=="9007199254740993")' > test/int.lua;;
 esac
 codex sandbox -c 'sandbox_mode="workspace-write"' -- bash -ec 'test ! -w .git; agent-check --files json.lua "test/$1.lua" -- "$2" "lua5.4 test/$1.lua" > result; git diff --cached --quiet' -- "$key" "$upstream"
 mv result "$d/$key.patch"
 )
done
checks=("$upstream" 'lua5.4 test/null.lua' 'lua5.4 test/fast.lua' 'lua5.4 test/int.lua')
check_integration(){ agent-check --combine "$d"/{null,fast,int}.patch -- "${checks[@]}" > "$d/combined"; }
git clone -q --shared . "$d/control"
git -C "$d/control" apply --3way "$d"/{null,fast,int}.patch
(cd "$d/control";bash -eo pipefail -c "$upstream"; lua5.4 test/fast.lua;lua5.4 test/int.lua; ! lua5.4 test/null.lua)
if check_integration 2>"$d/failure"; then exit 1;fi
cat "$d/failure"
test ! -s "$d/combined"
grep -Fq '[[]]' "$d/failure"
(cd "$d/fast";sed -i 's/and next(val) == nil then return/and val ~= json.null and next(val) == nil then return/' json.lua;agent-check --files json.lua test/fast.lua -- "$upstream" "lua5.4 test/fast.lua" > "$d/fast.patch")
check_integration
git clone -q --shared . "$d/final"
cd "$d/final";git apply --index "$d/combined"
for check in "${checks[@]}";do bash -eo pipefail -c "$check"; done
git write-tree
wc -c "$d/combined"

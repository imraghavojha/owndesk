#!/usr/bin/env bash
set -euo pipefail
job=$(realpath "$(dirname "$0")/../bin/owndesk-job")
work=$(mktemp -d)
name="test-$BASHPID-$RANDOM"
export XDG_STATE_HOME="$work/state"
cd "$work"
trap '"$job" clean "$name" || true; "$job" clean "$name-b" || true; rm -rf -- "$work"' EXIT

expect() {
    local result=0
    "$job" "${@:2}" || result=$?
    [[ $result == "$1" ]] || { echo "Expected $1 got $result" >&2; exit 1; }
}
# Missing units can still have Result=success and ExecMainStatus=0.
expect 1 status "$name"
# Send a literal variable through systemd and the service's shell.
# shellcheck disable=SC2016
expect 0 start "$name" -- bash -ec 'echo "$PWD" >actual; echo "$1"; echo failed >&2; exit 7' bash '$PATH'
expect 1 status "$name" --wait 5 >result
grep -x ExecMainStatus=7 result
grep -x Result=exit-code result
[[ $(cat actual) == "$PWD" ]]
expect 1 start "$name" -- true
[[ $("$job" logs "$name") == $'$PATH\nfailed' ]]
expect 0 clean "$name"
# systemd may report Result=success after SIGTERM.
# shellcheck disable=SC2016
expect 0 start "$name" -- bash -c 'kill -TERM "$$"'
expect 1 status "$name" --wait 5 >result
grep -x ExecMainStatus=15 result
expect 0 clean "$name"
# shellcheck disable=SC2016
expect 0 start "$name" -- bash -ec 'while [[ ! -e proceed && $SECONDS -lt 10 ]]; do sleep .1; done; echo done'
[[ $(systemctl --user show --value -p Slice "owndesk-job-$name.service") == background.slice ]]
expect 0 start "$name-b" -- true
expect 124 status "$name-b" "$name" --wait 1
expect 2 status "$name" '*'
expect 124 status "$name"
touch proceed
expect 0 status "$name" --wait 5 >result
grep -x ExecMainStatus=0 result
grep -x Result=success result
[[ $("$job" logs "$name") == "done" ]]
expect 0 status "$name" "$name-b" --wait 5 >result
grep -Fx "Id=owndesk-job-$name-b.service" result
expect 0 clean "$name-b"
expect 1 status "$name" "$name-b"
expect 0 start "$name-b" -- false
expect 1 status "$name" "$name-b" --wait 5
expect 0 clean "$name"
expect 1 status "$name"
expect 0 clean "$name-b"
# Collect two jobs that finish at different times within a single wait.
expect 0 start "$name" -- sleep .3
expect 0 start "$name-b" -- sleep .6
expect 0 status "$name" "$name-b" --wait 1
echo "Checked exit, signal, timeout, output, duplicate names, cleanup and reuse"

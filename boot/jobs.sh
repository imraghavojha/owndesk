#!/usr/bin/env bash
# Start and check are separate SSH logins to a fresh instance.
set -euo pipefail
[[ $1 == start || $1 == check ]]
[[ $2 == stock || $2 == linger || $2 == configured ]]
ok="$2-build"
bad="$2-fail"

expect() {
    local want=$1 rc=0
    shift
    "$@" || rc=$?
    [[ $rc == "$want" ]] || { echo "expected $want got $rc" >&2; exit 1; }
}

if [[ $1 == start ]]; then
    if [[ $2 == linger ]]; then sudo -n loginctl enable-linger "$USER"; fi
    loginctl show-user "$USER" -p Linger
    cd source
    # shellcheck disable=SC2016
    owndesk-job start "$ok" -- bash -ec '
        echo "start $1"
        sleep 24
        make test > "$1.checks"
        test "$(grep -c "test OK" "$1.checks")" = 3
        ./minigzip -c < zlib.h | gzip -dc | cmp - zlib.h
        echo "verified $1"
    ' bash "$ok"
    # shellcheck disable=SC2016
    owndesk-job start "$bad" -- bash -ec '
        echo "start $1"
        sleep 24
        echo "failure $1" >&2
        exit 7
    ' bash "$bad"
    expect 124 owndesk-job status "$bad" --wait 1
    expect 124 owndesk-job status "$ok"
    owndesk-job logs "$bad" | grep -Fx "start $bad"
    owndesk-job logs "$ok" | grep -Fx "start $ok"
    echo "started $2"
    exit
fi

# Check from a different working directory without the original terminal.
if [[ $2 == stock ]]; then
    for name in "$ok" "$bad"; do
        expect 1 owndesk-job status "$name" | tee status | grep -Fx 'LoadState=not-found'
        owndesk-job logs "$name" | grep -Fx "start $name"
    done
    echo "missing_rejected $2"
else
    owndesk-job status "$ok" --wait 8 | tee status
    grep -Fx ExecMainStatus=0 status
    owndesk-job logs "$ok" | grep -Fx "verified $ok"
    expect 1 owndesk-job status "$bad" --wait 8 | tee status
    grep -Fx ExecMainStatus=7 status
    owndesk-job logs "$bad" | grep -Fx "failure $bad"
    echo "jobs_verified $2"
fi
for name in "$ok" "$bad"; do
    owndesk-job clean "$name"
    expect 1 owndesk-job status "$name" | grep -Fx 'LoadState=not-found'
    expect 1 owndesk-job logs "$name" 2>/dev/null
done
echo "cleaned $2"

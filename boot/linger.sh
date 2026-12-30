#!/usr/bin/env bash
# Sourced by boot.sh inside a disposable GitHub-hosted runner.
# shellcheck disable=SC2154,SC2016
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && $PWD == "$RUNNER_TEMP"/guests.* ]]
run() { ssh -F ssh.conf -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=4 worker "$@"; }
out="$reports/linger.txt"
for mode in stock configured; do
    if [[ $mode == configured ]]; then
        git -C "$repo/focused" apply ../boot/linger.patch
        "$repo/focused/tools/cloud-init.sh" | cmp - "$repo/boot/owndesk.yaml"
        "$repo/focused/tools/cloud-init.sh" --worker | sha256sum | grep -q '^da6193c16492c9a3552c543402a46439f342e6e5123aaa2ebadfecd207360714 '
    fi
    "$repo/focused/tools/worker.sh" "$image" "$mode" 22345
    cd "$mode"
    sudo setfacl -m "u:$USER:rw" /dev/kvm
    ./start &
    pid=$!
    limit=$((SECONDS + 190))
    until run true 2>/dev/null; do
        kill -0 "$pid"
        (( SECONDS <= limit )) || exit 1
        sleep 1
    done
    run 'cloud-init status --wait && test -w /work && mountpoint -q /work'
    run 'cat > profile.yaml && cloud-init schema -c profile.yaml' < user-data
    run 'loginctl show-user "$USER" -p Linger' | tee observed
    echo "$mode $(cat observed)" >> "$out"
    if [[ $mode == configured ]]; then grep -Fx Linger=yes observed; else grep -Fx Linger=no observed; fi
    tar -C "$repo" -cf - source boot/jobs.sh | run 'tar xf - && cd source && ./configure > build.log && make -sj2 >> build.log'
    run "bash boot/jobs.sh start $mode"
    # Close the connection explicitly. ControlPersist must not keep a session alive.
    ssh -F ssh.conf -O exit worker
    disconnected=$SECONDS
    sleep 32
    echo "disconnected_s $((SECONDS - disconnected))" >> "$out"
    if [[ $mode == configured ]]; then
        run 'rc=0; owndesk-job status configured-build configured-fail --wait 10 > results || rc=$?
            test "$rc" = 1 && grep -Fxq ExecMainStatus=7 results && grep -Fxq ExecMainStatus=0 results && cat results' | grep -E '^(Id|ExecMainStatus|Result|SubState)=' >> "$out"
    fi
    run "bash boot/jobs.sh check $mode" > checked
    grep "^cleaned $mode$" checked
    grep -E '^(jobs_verified|missing_rejected|cleaned) ' checked >> "$out"
    if [[ $mode == configured ]]; then grep -Fx 'jobs_verified configured' checked; else grep -Fx 'missing_rejected stock' checked; fi
    ssh -F ssh.conf -O exit worker
    stop_guest
    cd ..
done
cat "$out"
trap - EXIT

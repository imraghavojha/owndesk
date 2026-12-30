#!/usr/bin/env bash
# Sourced by boot.sh on an ephemeral hosted runner. Expressions in SSH run in the guest.
# shellcheck disable=SC2154,SC2016
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && $PWD == "$RUNNER_TEMP"/guests.* ]]
"$repo/focused/tools/worker.sh" "$image" workstation 22345
cd workstation
sudo setfacl -m "u:$USER:rw" /dev/kvm
CPUS=4 MEMORY=6G ./start &
pid=$!
run() { ssh -F ssh.conf -o ControlPath=none -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=4 worker "$@"; }
limit=$((SECONDS+180))
until run true 2>/dev/null; do
    kill -0 "$pid"
    (( SECONDS <= limit )) || exit 1
    sleep 1
done
run 'cloud-init status --wait && test -w /work && mountpoint -q /work'
run 'test -x /usr/local/bin/owndesk && python3 --version && git --version && ssh -V'
tar -C "$repo" -cf - boot/team.py boot/team.patch focused/bin/owndesk-job focused/tests/owndesk-job.sh |
    run 'tar xf -'
run 'bash -seu' <<'GUEST'
cd focused
cmp bin/owndesk-job /usr/local/bin/owndesk-job
patch -p1 < ../boot/team.patch
tests/owndesk-job.sh
systemctl --version
GUEST
run 'python3 -IB boot/team.py /usr/local/bin/owndesk-job focused/bin/owndesk-job' | tee "$reports/team.jsonl"
jq -se 'length == 60 and all(.[]; .wall_ms>0)' "$reports/team.jsonl"
stop_guest
trap - EXIT

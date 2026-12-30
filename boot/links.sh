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
if [[ $EXPERIMENT == sshvm ]]; then
    client() (cd "../$1"; shift; ssh -F ssh.conf -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=4 "$@")
    "$repo/focused/tools/worker.sh" "../$image" ../peer 22346
    sudo setfacl -m "u:$USER:rw" /dev/kvm
    CPUS=2 MEMORY=3G ../peer/start &
    peer=$!
    stop_peer() { kill -TERM "$peer" 2>/dev/null || true; wait "$peer" || true; }
    trap 'stop_peer; stop_guest' EXIT
    limit=$((SECONDS+180))
    until client peer worker true 2>/dev/null; do
        kill -0 "$peer"
        (( SECONDS <= limit )) || exit 1
        sleep 1
    done
    client peer worker 'cloud-init status --wait && test -w /work'
    for name in workstation peer; do
        client "$name" worker "test ! -e /work/name && echo $name > /work/name"
        client "$name" -O check worker
        [[ $(client "$name" worker cat /work/name) == "$name" ]]
        [[ $(client "$name" -S none worker cat /work/name) == "$name" ]]
        client "$name" -G worker 2>/dev/null | grep '^controlpath control-' > "../$name/socket"
    done
    if cmp -s socket ../peer/socket; then exit 1; fi
    client workstation -O exit worker
    client peer -O check worker
    client peer -O exit worker
    stop_peer
    trap stop_guest EXIT
    run 'cat > ports.py && python3 -IB ports.py' < "$repo/boot/ports.py" | tee "$reports/ports.jsonl"
    jq -se 'length == 16 and all(.[] | select(.mode!="compete"); .ok==4)' "$reports/ports.jsonl"
fi
test "$(git -C "$repo/reference" rev-parse HEAD)" = d40d76f0d684dceb67251a382da00bfffab57d78
git -C "$repo/reference" archive HEAD |
    run 'set -eu; mkdir /work/base; cd /work/base; tar xf -; git init -q; git add -f .; git -c user.name=trial -c user.email=trial@localhost commit -qm base'
run 'cd /work/base && python3 -B -m unittest discover -s tests -p test_doctor.py'
python3 -Iu "$repo/boot/links.py" | tee "$reports/links.jsonl"
jq -se 'length == 16 and (map(.agents)|add) == 40' "$reports/links.jsonl"
run 'cd /work/base && test -z "$(git status --porcelain)" && test "$(git worktree list | wc -l)" -eq 1'
stop_guest
trap - EXIT

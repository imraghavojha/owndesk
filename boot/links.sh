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
test "$(git -C "$repo/reference" rev-parse HEAD)" = d40d76f0d684dceb67251a382da00bfffab57d78
git -C "$repo/reference" archive HEAD |
    run 'set -eu; mkdir /work/base; cd /work/base; tar xf -; git init -q; git add -f .; git -c user.name=trial -c user.email=trial@localhost commit -qm base'
run 'cd /work/base && python3 -B -m unittest discover -s tests -p test_doctor.py'
python3 -Iu "$repo/boot/links.py" | tee "$reports/links.jsonl"
jq -se 'length == 16 and (map(.agents)|add) == 40' "$reports/links.jsonl"
run 'cd /work/base && test -z "$(git status --porcelain)" && test "$(git worktree list | wc -l)" -eq 1'
stop_guest
trap - EXIT

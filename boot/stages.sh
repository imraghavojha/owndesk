#!/usr/bin/env bash
# Sourced by boot.sh on an ephemeral hosted runner. Expressions in SSH run in the guest.
# shellcheck disable=SC2154,SC2016
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && $PWD == "$RUNNER_TEMP"/guests.* ]]
"$repo/focused/tools/worker.sh" "$image" workstation 22345
cd workstation
sudo setfacl -m "u:$USER:rw" /dev/kvm
CPUS=6 MEMORY=10G ./start &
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
tar -C "$repo" -cf - runner/install.sh boot/branches.py "boot/$EXPERIMENT.patch" boot/receiver.patch boot/partial.patch code/.git focused/tests/agent-check.sh |
    run 'tar xf -'
run "bash -seu -- $EXPERIMENT" <<'GUEST'
set -o pipefail
CODEX_NON_INTERACTIVE=1 CODEX_RELEASE=0.180.0 sh runner/install.sh </dev/null
"$HOME/.local/bin/codex" --version | grep -qx 'codex-cli 0.180.0'
git -C code rev-parse HEAD | grep -qx 5a750d1a8cbf7911424c0d3515eadaba4a784d44
git -C code checkout -qf --detach HEAD
git -C code config extensions.worktreeConfig true
mkdir -p focused/bin
cp /usr/local/bin/{agent-capacity,agent-check} focused/bin/
(cd focused && patch -p1 < "../boot/$1.patch" && tests/agent-check.sh)
if [[ $1 == paths ]]; then
    mkdir -p choices/{attributes,slices}
    cp focused/bin/{agent-check,agent-capacity} choices/attributes/
    (cd focused && patch -p1 < ../boot/partial.patch && tests/agent-check.sh)
    cp focused/bin/{agent-check,agent-capacity} choices/slices/
elif [[ $1 == extract ]]; then
    mkdir -p choices/{narrow,reset}
    cp focused/bin/{agent-check,agent-capacity} choices/narrow/
    (cd focused && patch -p1 < ../boot/receiver.patch && tests/agent-check.sh)
    cp focused/bin/{agent-check,agent-capacity} choices/reset/
elif [[ $1 == selection ]]; then
    mkdir -p choices/{dense,selected}
    cp focused/bin/{agent-check,agent-capacity} choices/selected/
    sed -i 's/set --cone --sparse-index --/set --cone --/' focused/bin/agent-check
    (cd focused && tests/agent-check.sh)
    cp focused/bin/{agent-check,agent-capacity} choices/dense/
else
    mkdir -p choices/{editor,review,both}
    for mode in editor both; do
        sed 's/--no-sparse-index/--sparse-index/' /usr/local/bin/owndesk > "choices/$mode/owndesk"
        chmod +x "choices/$mode/owndesk"
    done
    for mode in review both; do
        cp focused/bin/{agent-check,agent-capacity} "choices/$mode/"
    done
fi
GUEST
run "PATH=\"\$HOME/.local/bin:\$PATH\" python3 -Bu boot/branches.py $EXPERIMENT" | tee "$reports/branches.jsonl"
rows=48
if [[ $EXPERIMENT != stages ]]; then rows=32; fi
jq -se --argjson n "$rows" 'length == $n and (map(.n)|add) == ($n * 2.5) and all(group_by(.n)[]; ([.[].trees] | unique | length)==1)' "$reports/branches.jsonl"
stop_guest
trap - EXIT

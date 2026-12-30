#!/usr/bin/env bash
# Exercise the exact compressed user data on freshly signed Ubuntu cloud images.
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && $(uname -m) == x86_64 ]]
version=$1 repo=$PWD
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    qemu-system-x86 qemu-utils genisoimage ubuntu-keyring seabios
mkdir reports
focused/tools/cloud-init.sh > owndesk-headless.yaml
gzip -9n -c owndesk-headless.yaml > owndesk-headless.yaml.gz
gzip -dc owndesk-headless.yaml.gz | cmp - owndesk-headless.yaml
test "$(stat -c %s owndesk-headless.yaml.gz)" -le 16384
{
    wc -c owndesk-headless.yaml{,.gz}
    sha256sum owndesk-headless.yaml{,.gz}
    uname -srm
} | tee reports/host.txt
git -C reference diff --binary HEAD^ HEAD > fix
git -C reference diff --binary HEAD^ HEAD -- tests/test_doctor.py > regression
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
focused/tools/ubuntu.sh "$version" "$d/ubuntu"
focused/tools/worker.sh "$d/ubuntu/base.qcow2" "$d/worker" 22432
cd "$d/worker"
# NoCloud supplies the key through metadata. No guest keys in the payload.
printf 'public-keys:\n  - %s\n' "$(cat key.pub)" >> meta-data
cp "$repo/owndesk-headless.yaml.gz" user-data
genisoimage -quiet -output seed.iso -volid cidata -joliet -rock user-data meta-data
run() { ssh -F ssh.conf -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=4 worker "$@"; }
sudo -n setpriv --reuid="$USER" --regid=kvm --init-groups --reset-env ./start &
pid=$!
cleanup() { kill "$pid" 2>/dev/null || true; wait "$pid" || true; rm -rf -- "$d"; }
trap cleanup EXIT
limit=$((SECONDS+150))
until run true 2>/dev/null; do
    kill -0 "$pid"
    if (( SECONDS > limit )); then
        grep -iE 'failed|error|cloud-init' boot.log | grep -viE 'ssh-|AAA|SHA256:' | tail -12
        exit 1
    fi
    sleep 1
done
timeout 360 ssh -F ssh.conf worker 'cloud-init status --wait'
run 'git --version && python --version && cloud-init --version' | tee -a "$repo/reports/host.txt"
for f in agent-check agent-capacity owndesk owndesk-job; do
    run "test -x /usr/local/bin/$f && cat /usr/local/bin/$f" | cmp - "$repo/focused/bin/$f"
done
run 'cat /usr/local/share/owndesk/shell.md' | cmp - <(sed '/^# Private desktop/,$d' "$repo/focused/AGENTS.md")
tar -C "$repo" -cf - reference | run 'tar xf - && git -C reference checkout -q --detach HEAD^'
test_cmd="cd tests && python3 -B -m unittest test_doctor.OrphanTests.test_the_folder_of_vite_plus_does_not_make_a_program_a_dev_server"
verify="cd reference && agent-check --combine - -- '$test_cmd'"
rc=0
run "$verify" < "$repo/regression" > wrong 2> err || rc=$?
[[ $rc == 1 && ! -s wrong ]]
grep -Fq test_the_folder_of_vite_plus err
run "$verify" < "$repo/fix" > checked
cmp checked "$repo/fix"
echo '{"tools":4,"guide":true,"regression":"caught","patch":"identical"}' | tee "$repo/reports/compressed.jsonl"

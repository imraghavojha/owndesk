#!/usr/bin/env bash
# One run per clean Ubuntu VM. Do not reuse accounts, profiles or T3OS state.
set -euo pipefail
cd -- "$(dirname -- "$0")/../.."
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 && $UID != 0 && $(cat /proc/1/comm) == systemd ]]
[[ ${RUNNER_ENVIRONMENT:-} == github-hosted || ${PAIRED_DISPOSABLE_VM:-} == yes ]]
[[ -s /sys/fs/cgroup/cgroup.controllers || -r /sys/fs/cgroup/cgroup.controllers ]]
[[ $1 =~ ^[0-9]{1,9}$ ]]
for account in labown labt3 labopt; do
    if id "$account" &>/dev/null || [[ -e /home/$account ]]; then
        echo 'Start on a fresh VM.' >&2
        exit 1
    fi
done
[[ ! -e /tmp/t3os-spaces && ! -e /usr/local/lib/t3os && ! -e /etc/xdg/t3os ]]
own=78da6b070d661f483a5c88e9487ad74b8fea357c
t3=808d72338a3f6459b57f8f6be5b9ac6f38ce233f
git merge-base --is-ancestor "$own" HEAD
work=$(mktemp -d)
git clone --quiet --depth=1 -b v0.0.6 https://github.com/pingdotgg/t3os.git "$work/t3os"
[[ $(git -C "$work/t3os" rev-parse HEAD) == "$t3" ]]
mkdir -p reports
cpus=$(lscpu -p=CPU,CORE | awk -F, '!/^#/ && !seen[$2]++ && n<2 {a[n++]=$1} END {if(n!=2) exit 1; print a[0] "," a[1]}')
chrome=$(/usr/bin/google-chrome-stable --version)
digest=$(sha256sum /opt/google/chrome/chrome | cut -d' ' -f1)
jq -nc --arg kernel "$(uname -r)" --arg cpu "$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-)" \
    --arg cpus "$cpus" --arg chrome "$chrome" --arg digest "$digest" --arg image "${ImageVersion:-manual}" \
    --arg own "$own" --arg t3 "$t3" --arg harness "$(git rev-parse HEAD)" --arg run "${GITHUB_RUN_ID:-manual}" \
    --argjson seed "$1" --arg suite "$(jq -er .suite bench/cloud-paired/plan.json)" \
    '{event:"host",kernel:$kernel,cpu:$cpu,cpus:$cpus,chrome:$chrome,chrome_sha256:$digest,image:$image,
      own:$own,t3:$t3,harness:$harness,run:$run,seed:$seed,suite:$suite}' | tee reports/host.jsonl
systemd-run --version
systemd-run --help | grep expand-environment
ls -l /usr/bin/google-chrome*
df -h .

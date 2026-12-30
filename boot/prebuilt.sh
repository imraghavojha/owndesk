#!/usr/bin/env bash
# Run on disposable GitHub-hosted runners. Only aggregate data leaves the runner.
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && $(uname -m) == x86_64 ]]
version=$1 repo=$PWD
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    guestfs-tools isc-dhcp-client passt- qemu-system-x86 qemu-utils genisoimage ubuntu-keyring seabios
mkdir reports runner
cp benchmark/bench/agents/{replay,workloads}.py runner/
sed 's/assert not (Path.home()\/"\.codex").exists()/assert (Path.home()\/".codex"\/"AGENTS.md").is_file()/' \
    boot/worker_client.py > runner/worker_client.py
grep -q AGENTS.md runner/worker_client.py
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
cd "$d"
for kernel in /boot/vmlinuz-*; do
    release=${kernel#/boot/vmlinuz-}
    [[ -d /lib/modules/$release ]] || continue
    # shellcheck disable=SC2024
    sudo cat "$kernel" > vmlinuz
    break
done
as_worker=(sudo -n setpriv --reuid="$USER" --regid=kvm --init-groups --reset-env)
"${as_worker[@]}" test -w /dev/kvm
start=$SECONDS
"${as_worker[@]}" env LIBGUESTFS_BACKEND=direct LIBGUESTFS_BACKEND_SETTINGS=force_kvm \
    SUPERMIN_KERNEL="$PWD/vmlinuz" SUPERMIN_KERNEL_VERSION="$release" SUPERMIN_MODULES="/lib/modules/$release" \
    "$repo/focused/tools/ubuntu.sh" --prepare "$version" built "$repo/focused/tools/codex.sh"
image=$d/built/base.qcow2
test ! -w "$image"
qemu-img check "$image"
sha256sum "$image" > original
{
    echo "download_build_s $((SECONDS-start))"
    uname -srm
    virt-customize --version
    du -B1 built/base.qcow2
} | tee "$repo/reports/host.txt"

tick() { date +%s%3N; }
check_worker() (
    set -euo pipefail
    name=$1
    start=$(tick)
    "$repo/focused/tools/worker.sh" "$image" "$name" "$2"
    cd "$name"
    if [[ $name != ordinary ]]; then
    sed -i 's/user,id=net,hostfwd=/user,id=net,restrict=on,hostfwd=/' start
    grep -q restrict=on start
    cat > network-config <<'NET'
version: 2
ethernets:
  local:
    match: {name: "e*"}
    addresses: [10.0.2.15/24]
    optional: true
NET
    genisoimage -quiet -output seed.iso -volid cidata -joliet -rock user-data meta-data network-config
    fi
    run() { ssh -F ssh.conf -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=4 worker "$@"; }
    "${as_worker[@]}" ./start &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
    limit=$((SECONDS+150))
    until run true 2>/dev/null; do
        kill -0 "$pid"
        if (( SECONDS > limit )); then tail -20 boot.log; exit 1; fi
        sleep 1
    done
    login=$(tick)
    timeout 120 ssh -F ssh.conf worker 'cloud-init status --wait'
    cloud=$(tick)
    run "bash -seu -- $name" <<'TRACE' | tee -a "$repo/reports/host.txt"
echo "$1"
systemd-analyze time | head -1
systemd-analyze blame | head -8 | grep -E ' [a-z0-9-]+[.](service|target|socket|mount)$' || true
sudo cloud-init analyze blame | head -8 || true
systemctl show --all '*.service' -p Id,ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic,Result,ActiveEnterTimestampMonotonic,InactiveExitTimestampMonotonic | python3 -c '
import re,sys
entries=[]
for unit in sys.stdin.read().strip().split("\n\n"):
    row=dict(line.split("=",1) for line in unit.splitlines() if "=" in line)
    name=row.get("Id","")
    if not re.fullmatch(r"[A-Za-z0-9_-]+[.]service",name):
        continue
    for field,started,stopped in [("exec","ExecMainStart","ExecMainExit"),("setup","InactiveExit","ActiveEnter")]:
        a,b=(int(row.get(f+"TimestampMonotonic",0)) for f in (started,stopped))
        if b-a>500000 and a>0:
            entries.append((round((b-a)/1e6,3),name,field,row.get("Result"),round(a/1e6,3)))
for entry in sorted(entries,reverse=True)[:12]:
    print(*entry)
'
systemctl list-units --state=failed --plain --no-legend | awk '/^[a-zA-Z0-9_-]+[.]service / {print "failed",$1}'
for service in cloud-final systemd-networkd-wait-online ssh; do
    printf '%s ' "$service"
    systemctl show -p ActiveEnterTimestampMonotonic --value "$service"
done
TRACE
    run "bash -seu -- $name" <<'SH'
test ! -e .codex/auth.json
test -L .codex/AGENTS.md
cmp .codex/AGENTS.md /usr/local/share/owndesk/shell.md
codex --version | grep -Fx "codex-cli 0.180.0"
test -d /work && test -w /work
test ! -w /opt/codex/bin/codex
if [[ $1 != ordinary ]]; then test -z "$(ip route show default)"; fi
SH
    ready=$cloud
    run 'systemctl show -p Result,ExecMainStatus,ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic pollinate.service || true' | tee -a "$repo/reports/host.txt"
    run 'cat /etc/machine-id /etc/ssh/ssh_host_ed25519_key.pub .ssh/authorized_keys' > ids
    test "$(wc -l < ids)" == 3
    grep -Fxq "$(cat key.pub)" ids
    tar -C "$repo" -cf - runner source | run 'tar xf - && mv source /work/source'
    transfer=$(tick)
    run "bash -seu -- $name" <<'SH'
cd /work/source
./configure > build.log
make -sj2 all >> build.log
echo "start client $(date +%s%3N)"
python3 -B "$HOME/runner/worker_client.py" "$1"
echo "stop client $(date +%s%3N)"
agent-check --files zutil.c -- -j1 'git diff --cached --check' './configure > build.log && make -sj2 test test64 >> build.log && test "$(grep -c "test OK" build.log)" = 3' > /work/change
git diff --binary -- zutil.c | cmp /work/change -
test ! -e "$HOME/.codex/auth.json"
sync
SH
    finish=$(tick)
    run 'cat /work/change' > received
    git -C "$repo/source" apply --check "$PWD/received"
    grep -Fq "diagnostic $name" received
    printf '{"worker":"%s","first_login_ms":%d,"transfer_ms":%d,"ready_ms":%d,"finish_ms":%d,"system_bytes":%s,"calls":8}\n' \
       "$name" "$((login-start))" "$((transfer-ready))" "$((ready-start))" "$((finish-start))" "$(du -B1 system.qcow2 | cut -f1)" \
       | tee -a "$repo/reports/prepared.jsonl"
)
check_worker ordinary 22350
check_worker first 22351
for n in 1 2 3; do test "$(sed -n "${n}p" ordinary/ids)" != "$(sed -n "${n}p" first/ids)"; done
sha256sum -c original

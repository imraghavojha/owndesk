# shellcheck shell=bash disable=SC2016,SC2154
# Sourced by boot.sh after verification of a fresh Ubuntu Minimal disk.
[[ $RUNNER_ENVIRONMENT == github-hosted && $dir == "$RUNNER_TEMP"/guests.* && $PWD == "$dir" ]]
stock=$image
tick() { date +%s%3N; }
size() { du -B1 "$1" | cut -f1; }

# Stage just the large package transaction. Every worker still runs the entire
# original cloud-init profile, including refreshing the indexes on first use.
python3 - "$repo/boot/owndesk.yaml" <<'PY' > prepare
import sys,yaml
from pathlib import Path
cfg=yaml.safe_load(Path(sys.argv[1]).read_text())
apt,=[f for f in cfg["write_files"] if f["path"]=="/etc/apt/apt.conf.d/90-owndesk"]
Path("apt-options").write_text(apt["content"])
line,=[s for s in cfg["runcmd"][0].replace(chr(92)+"\n","").splitlines() if s.startswith("apt-get ")]
assert "build-essential" in line and "--no-install-recommends" in line
print("#!/bin/sh\nset -eu\nexport DEBIAN_FRONTEND=noninteractive")
print("grep -c '^nameserver' /etc/resolv.conf || true")
print("apt-get update -qq -o APT::Update::Error-Mode=any")
print(line)
print("apt-get check -qq; test -z \"$(dpkg --audit)\"")
print("truncate -s 0 /etc/machine-id")
print("test ! -s /etc/machine-id && test ! -s /var/lib/dbus/machine-id")
print("test -z \"$(find /root /home /etc/ssh -name 'ssh_host_*' -o -name authorized_keys)\"")
print("test ! -e /var/lib/cloud/instance && test ! -s /var/lib/systemd/random-seed")
PY
start=$(tick)
qemu-img create -q -f qcow2 -F qcow2 -b "$dir/$stock" stage.qcow2
# The appliance only touches the disposable copy. The source is read-only.
chmod 0400 "$stock"
sudo env LIBGUESTFS_BACKEND=direct virt-customize --format qcow2 -a "$dir/stage.qcow2" \
    --upload "$dir/apt-options:/etc/apt/apt.conf.d/90-owndesk" --chmod 0644:/etc/apt/apt.conf.d/90-owndesk \
    --run "$dir/prepare" --no-logfile
sudo chown "$(id -u):$(id -g)" stage.qcow2
prepared=$(tick)
qemu-img check -f qcow2 stage.qcow2
qemu-img convert -f qcow2 -O qcow2 -c -o compression_type=zstd stage.qcow2 ready.img
chmod 0400 ready.img
sync ready.img
finish=$(tick)
qemu-img check -f qcow2 ready.img
qemu-img compare -f qcow2 -F qcow2 stage.qcow2 ready.img
sha256sum "$stock" ready.img > roots
printf '{"build_ms":%d,"convert_ms":%d,"stock_bytes":%s,"ready_bytes":%s}\n' \
  "$((prepared-start))" "$((finish-prepared))" "$(size "$stock")" "$(size ready.img)" > "$reports/template.jsonl"

profiles=(stock-1 ready-2 ready-3 stock-4)
template_instance() {
    image=$stock
    if [[ $profile == ready-* ]]; then image=ready.img; fi
    key="$dir/key-$profile"
    ssh-keygen -q -t ed25519 -N '' -C guest -f "$key"
    begin=$(tick)
}

template_verify() {
    local info
    # Compare identities locally. Do not export identifiers or keys.
    "${remote[@]}" 'set -eu; cat /etc/machine-id; cat /etc/ssh/ssh_host_ed25519_key.pub; cat .ssh/authorized_keys' > "ids-$profile"
    [[ $(wc -l < "ids-$profile") == 3 ]]
    grep -Fxq "$(cat "$key.pub")" "ids-$profile"
    head -1 "ids-$profile" | grep -qE '^[0-9a-f]{32}$'
    info=$("${remote[@]}" 'set -eu; test ! -e .previous; touch .previous
        python -c "import requests,bs4,PIL,sqlite3,venv"
        sudo apt-get check -qq; test -z "$(dpkg --audit)"; sync
        dpkg-query -W | sha256sum | cut -d" " -f1; df -B1 --output=used / | tail -1
        dpkg-query -W | wc -l')
    readarray -t data <<< "$info"
    [[ ${#data[@]} == 3 && ${data[0]} =~ ^[a-f0-9]{64}$ ]]
    printf '{"arm":"%s","ready_ms":%d,"verified_ms":%d,"package_hash":"%s","used_bytes":%s,"packages":%d,"overlay_bytes":%s}\n' \
        "$profile" "$((ready-begin))" "$((verified-begin))" "${data[0]}" "${data[1]}" "${data[2]}" "$(size "$profile.qcow2")" | tee -a "$reports/template.jsonl"
}

template_done() {
    sha256sum -c roots
    for line in 1 2 3; do
        count=$(for f in ids-*; do sed -n "${line}p" "$f"; done | sort -u | wc -l)
        [[ $count == 4 ]]
    done
    jq -se 'length==5 and ([.[1:][] | .package_hash]|unique|length)==1' "$reports/template.jsonl"
    echo 'Independent identities and matching packages verified'
}

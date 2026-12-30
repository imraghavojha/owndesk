# shellcheck shell=bash disable=SC2016,SC2154
# Sourced by boot.sh after verification of a fresh Ubuntu Minimal disk.
[[ $RUNNER_ENVIRONMENT == github-hosted && $dir == "$RUNNER_TEMP"/guests.* && $PWD == "$dir" ]]
stock=$image
tick() { date +%s%3N; }
size() { du -B1 "$1" | cut -f1; }

# Stage just the large package transaction. Every worker still runs the entire
# original cloud-init profile, including refreshing the indexes on first use.
"$repo/focused/tools/cloud-init.sh" --preinstall > prepare
digest=45d7f593f9e8788eeb7ec133fdb6be2d6ae8f122f48e670ebd4a5e530327d4f9
if [[ ${offline:-false} == true ]]; then digest=d4a7bd2e1698de077b343a4cd57b8cdd824f65c07966fad86f64e40e8b4fcb88; fi
echo "$digest  prepare" | sha256sum -c -
sh -n prepare
cat > audit <<'SH'
#!/bin/sh
set -eu
apt-get check -qq
test -z "$(dpkg --audit)"
test ! -s /etc/machine-id && test ! -s /var/lib/dbus/machine-id
test -z "$(find /root /home /etc/ssh -name 'ssh_host_*' -o -name authorized_keys)"
test ! -e /var/lib/cloud/instance && test ! -s /var/lib/systemd/random-seed
SH
sudo setfacl -m "u:$USER:rw" /dev/kvm
export LIBGUESTFS_BACKEND=direct
# Some Ubuntu runners have no kernel readable by the unprivileged builder.
# Use an owner-only copy, with its matching module tree, for this appliance.
for kernel in /boot/vmlinuz-*; do
    version=${kernel#/boot/vmlinuz-}
    [[ -d /lib/modules/$version ]] || continue
    stat -c 'builder kernel %n %a' "$kernel"
    export SUPERMIN_KERNEL_VERSION="$version"
    export SUPERMIN_MODULES="/lib/modules/$version"
    export SUPERMIN_KERNEL="$dir/vmlinuz-$version"
    # Only the read needs privilege. The appliance file belongs to the user.
    # shellcheck disable=SC2024
    sudo cat "$kernel" > "$SUPERMIN_KERNEL"
    break
done
test -r "$SUPERMIN_KERNEL"
start=$(tick)
builder=()
if [[ $EXPERIMENT == packed || $EXPERIMENT == factory ]]; then
    # Change only this subprocess's group, leaving the account unchanged.
    builder=(sudo runuser -u "$USER" -g kvm -- env "LIBGUESTFS_BACKEND=direct"
        "LIBGUESTFS_BACKEND_SETTINGS=force_kvm" "SUPERMIN_KERNEL=$SUPERMIN_KERNEL"
        "SUPERMIN_KERNEL_VERSION=$SUPERMIN_KERNEL_VERSION" "SUPERMIN_MODULES=$SUPERMIN_MODULES")
    "${builder[@]}" id
    "${builder[@]}" test -w /dev/kvm
fi
if [[ $EXPERIMENT == factory ]]; then
    install -m 755 "$repo/boot/ubuntu.sh" "$repo/focused/tools/ubuntu.sh"
    "${builder[@]}" "$repo/focused/tools/ubuntu.sh" --prepare "$1" built
    test ! -w built/base.qcow2
    mv built/base.qcow2 ready.img
    qemu-img check ready.img
    sha256sum "$stock" ready.img > roots
    printf '{"download_and_build_ms":%d,"stock_bytes":%s,"ready_bytes":%s}\n' \
        "$(( $(tick) - start ))" "$(size "$stock")" "$(size ready.img)" > "$reports/template.jsonl"
    return
fi
qemu-img create -q -f qcow2 -F qcow2 -b "$dir/$stock" stage.qcow2
# The appliance only touches the disposable copy. The source is read-only.
chmod 0400 "$stock"
"${builder[@]}" virt-customize --format qcow2 -a "$dir/stage.qcow2" \
    --run "$dir/prepare" --truncate /etc/machine-id --run "$dir/audit" --no-logfile

prepared=$(tick)
if [[ $EXPERIMENT == sparsevm || $EXPERIMENT == packed ]]; then
    "${builder[@]}" virt-sparsify --in-place --format qcow2 "$dir/stage.qcow2"
fi
qemu-img check -f qcow2 stage.qcow2
qemu-img convert -f qcow2 -O qcow2 -c -o compression_type=zstd stage.qcow2 ready.img
chmod 0400 ready.img
sync ready.img
qemu-img check -f qcow2 ready.img
qemu-img compare -f qcow2 -F qcow2 stage.qcow2 ready.img
finish=$(tick)
sha256sum "$stock" ready.img > roots
printf '{"build_ms":%d,"convert_ms":%d,"stock_bytes":%s,"ready_bytes":%s}\n' \
  "$((prepared-start))" "$((finish-prepared))" "$(size "$stock")" "$(size ready.img)" > "$reports/template.jsonl"

profiles=(ready-1 stock-2 stock-3 ready-4)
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
    # The optional preparation script must refuse a worker with an identity.
    sudo setfacl -m "u:$USER:rw" /dev/kvm
    qemu-img create -q -f qcow2 -F qcow2 -b "$dir/ready-1.qcow2" initialized.qcow2
    if virt-customize --format qcow2 -a initialized.qcow2 --run prepare --no-logfile >audit.out 2>&1; then
        echo "Prepared an already initialized worker" >&2
        exit 1
    fi
    grep -F "Use a fresh, never booted Ubuntu cloud image." audit.out
}

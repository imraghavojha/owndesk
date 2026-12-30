#!/usr/bin/env bash
# Sourced from boot.sh on a fresh hosted runner.
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && $PWD == "$RUNNER_TEMP"/guests.* ]]
"$repo/focused/tools/worker.sh" "$image" workstation 22345
cd workstation
# Explicit -device declarations can precede implicit if=virtio disks on the PCI bus.
sed -i 's|file=system.qcow2,format=qcow2,if=virtio,discard=unmap|file=system.qcow2,format=qcow2,if=none,id=os,discard=unmap -device virtio-blk-pci,drive=os,bootindex=1|' start
grep -q 'drive=os,bootindex=1' start
# Disks have no data or partitions. Give each a stable serial for the guest.
for disk in ext4 xfs btrfs; do
    qemu-img create -q -f qcow2 "$disk.img" 9G
    sed -i "/^    -device virtio-rng-pci /i\\    -drive file=$disk.img,if=none,format=qcow2,id=$disk,discard=unmap -device virtio-blk-pci,drive=$disk,serial=branch-$disk \\\\" start
done
bash -n start
sudo setfacl -m "u:$USER:rw" /dev/kvm
CPUS=4 MEMORY=6G ./start &
pid=$!
run() { ssh -F ssh.conf -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=4 worker "$@"; }
limit=$((SECONDS + 180))
until run true 2>/dev/null; do
    kill -0 "$pid"
    if (( SECONDS >= limit )); then
        wc -c boot.log >&2
        run true || :
        grep -aiE "failed|error|panic|mounting|booting" boot.log | tail -18 >&2 || :
        exit 1
    fi
    sleep 1
done
run 'cloud-init status --wait && test -w /work'
tar -C "$repo" -cf - runner/install.sh boot/branches.py code/.git | run 'tar -xf -'
run 'bash -seu' <<'GUEST'
set -o pipefail
test -x /usr/local/bin/owndesk
sudo DEBIAN_FRONTEND=noninteractive apt-get install -qy --no-install-recommends btrfs-progs xfsprogs fuse-overlayfs
CODEX_NON_INTERACTIVE=1 CODEX_RELEASE=0.180.0 sh runner/install.sh </dev/null
"$HOME/.local/bin/codex" --version
git -C code rev-parse HEAD | grep -qx 5a750d1a8cbf7911424c0d3515eadaba4a784d44
for disk in ext4 xfs btrfs; do
    dev=/dev/disk/by-id/virtio-branch-$disk
    test -b "$dev"
    test "$(sudo blockdev --getsize64 "$dev")" = 9663676416
    if sudo blkid "$dev"; then exit 1; fi
    sudo "mkfs.$disk" -q "$dev"
    sudo mkdir "/mnt/$disk"
    flags=noatime
    if [[ $disk == btrfs ]]; then flags+=,user_subvol_rm_allowed; fi
    sudo mount -o "$flags" "$dev" "/mnt/$disk"
    sudo chown "$(id -u):$(id -g)" "/mnt/$disk"
    findmnt -T "/mnt/$disk" -no SOURCE,FSTYPE,OPTIONS
done
GUEST
run 'PATH="$HOME/.local/bin:$PATH" python3 -Bu boot/branches.py' "$EXPERIMENT" | tee "$reports/branches.jsonl"
run 'sync; sudo umount /mnt/{xfs,btrfs,ext4}'
stop_guest
trap - EXIT
for disk in ext4 xfs btrfs; do qemu-img check "$disk.img"; done

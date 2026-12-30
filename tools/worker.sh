#!/usr/bin/env bash
# Prepare a private Ubuntu/KVM worker. Only the project disk is reused between workers.
set -euo pipefail
umask 077
if [[ $# -lt 3 || $# -gt 4 || ! $3 =~ ^[1-9][0-9]{3,4}$ ]] || (( $3 < 1024 || $3 > 65535 )); then
    echo "Usage: worker.sh UBUNTU.qcow2 NEW_DIRECTORY SSH_PORT [PROJECT.qcow2]" >&2
    exit 2
fi
profile=$(realpath -- "$(dirname -- "$0")/cloud-init.sh")
base=$(realpath -e -- "$1")
if [[ $# == 4 ]]; then
    project=$(realpath -e -- "$4")
    if [[ -w $project ]]; then
        echo "Use a stopped worker's read-only project disk. See docs/agents.md." >&2
        exit 1
    fi
fi
mkdir -- "$2"
cd -- "$(realpath -e -- "$2")"
qemu-img create -q -f qcow2 -F qcow2 -b "$base" system.qcow2 16G
if [[ $# == 4 ]]; then
    qemu-img create -q -f qcow2 -F qcow2 -b "$project" project.qcow2
else
    # Ubuntu Minimal's default user has UID and GID 1000.
    truncate -s 16G empty.raw
    mkfs.ext4 -q -L owndesk -E root_owner=1000:1000 empty.raw
    qemu-img convert -f raw -O qcow2 empty.raw project.qcow2
    rm empty.raw
fi
ssh-keygen -q -t ed25519 -N '' -C worker -f key
printf 'instance-id: %s\n' "$(cat /proc/sys/kernel/random/uuid)" > meta-data
"$profile" --worker > user-data
cat >> user-data <<EOF
mounts:
  - ["LABEL=owndesk", /work, ext4, "defaults,nodev,nosuid", "0", "2"]
ssh_authorized_keys:
  - $(cat key.pub)
EOF
genisoimage -quiet -output seed.iso -volid cidata -joliet -rock user-data meta-data
cat > ssh.conf <<EOF
Host worker
    HostName 127.0.0.1
    Port $3
    User ubuntu
    IdentityFile key
    IdentitiesOnly yes
    ControlMaster auto
    ControlPath control-%C
    ControlPersist 60
    UserKnownHostsFile known_hosts
    StrictHostKeyChecking accept-new
EOF
cat > start <<SH
#!/usr/bin/env bash
set -eu
cd -- "\$(dirname -- "\$(realpath -- "\$0")")"
exec qemu-system-x86_64 -nodefaults -machine q35,accel=kvm -cpu host \\
    -smp "\${CPUS:-2}" -m "\${MEMORY:-3G}" -display none -serial file:boot.log \\
    -drive file=system.qcow2,format=qcow2,if=virtio,discard=unmap \\
    -drive file=project.qcow2,format=qcow2,if=virtio,discard=unmap \\
    -drive file=seed.iso,format=raw,if=virtio,readonly=on \\
    -device virtio-rng-pci -device virtio-net-pci,netdev=net \\
    -netdev user,id=net,hostfwd=tcp:127.0.0.1:$3-:22
SH
chmod 700 start
printf 'In %q run ./start. From the same directory, wait for setup over SSH.\n' "$PWD"
echo "ssh -F ssh.conf worker 'cloud-init status --wait && mountpoint -q /work && test -w /work'"

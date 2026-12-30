#!/usr/bin/env bash
# Start a fresh Linux guest for one script and pass its stdin as a file.
set -euo pipefail
image=$(realpath -e -- "$1")
kernel=$(realpath -e -- "$2")
job=$(mktemp -d)
trap 'rm -rf -- "$job"' EXIT
cd "$job"
printf '%s\n' "$3" > run
cat > input
tar cf task.tar run input
qemu-system-x86_64 -nodefaults -display none -no-reboot -machine q35,accel=kvm -cpu host \
    -smp "${CPUS:-2}" -m "${MEMORY:-256M}" -serial file:boot.log -kernel "$kernel" \
    -append 'root=/dev/vda rw rootfstype=ext4 console=ttyS0 quiet init=/opt/once' \
    -drive file="$image",format=raw,if=virtio,snapshot=on \
    -drive file=task.tar,format=raw,if=virtio,readonly=on \
    -device virtio-serial-pci \
    -chardev file,id=out,path=stdout -device virtserialport,chardev=out,nr=1,name=out \
    -chardev file,id=err,path=stderr -device virtserialport,chardev=err,nr=2,name=err \
    -chardev file,id=exit,path=status -device virtserialport,chardev=exit,nr=3,name=status
cat stdout
cat stderr >&2
if ! grep -Eq '^[0-9]{1,3}$' status; then cat boot.log >&2; exit 125; fi
exit "$(<status)"

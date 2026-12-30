#!/bin/sh
# Guest init, installed into the exported filesystem before starting QEMU.
set -eu
[ "$$" = 1 ] && [ -b /dev/vdb ] && [ -c /dev/vport0p3 ] || exit 1
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
trap '/sbin/busybox poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mkdir -p /dev/pts /dev/shm
mount -t devpts devpts /dev/pts
mount -t tmpfs -o mode=1777 tmpfs /dev/shm
/sbin/busybox hostname localhost
/sbin/busybox ip link set lo up
cd /work
rc=0
# The child expands $job after switching user.
# shellcheck disable=SC2016
setpriv --reuid=ubuntu --regid=ubuntu --clear-groups --reset-env --no-new-privs \
    bash -ec '
        job=$(mktemp -d)
        tar xf - -C "$job"
        exec bash -eo pipefail "$job/run" < "$job/input"
    ' </dev/vdb >/dev/vport0p1 2>/dev/vport0p2 || rc=$?
echo "$rc" >/dev/vport0p3

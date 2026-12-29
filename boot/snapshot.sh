# shellcheck shell=bash disable=SC2016,SC2154
# Sourced by the upstream test on an ephemeral hosted runner. No image or keys leave this job.
set -euo pipefail
cd "$GITHUB_WORKSPACE"
[[ $RUNNER_ENVIRONMENT == github-hosted && $work == "$GITHUB_WORKSPACE/t3os/stick/.cache/vm" ]]
[[ $(readlink "/proc/$vm/exe") == */qemu-system-x86_64 ]]
box 'test "$(hostname)" = t3os-vm && test "$(id -un)" = tester && sudo -n fstrim -a && sudo -n sync'
# Upstream ignores ACPI power keys. Reuse the upstream test's normal QEMU cleanup
# after sync. The two images include identical filesystem journal state.
kill "$vm"
wait "$vm" || true
vm=
mv "$work/disk.qcow2" "$work/stock.qcow2"
mv "$work/vars.fd" "$work/boot.fd"
rm "$work/t3os.iso"
mv reports original
mkdir reports
mv original reports
df -h /
qemu-img --version
bytes() { du -B1 "$1" | cut -f1; }
tick() { date +%s%3N; }
image="$work/stock.qcow2"
qemu-img check -f qcow2 "$image"
for format in plain zstd; do
    flags=()
    if [[ $format == zstd ]]; then flags=(-c -o compression_type=zstd); fi
    start=$(tick)
    dest="$work/$format.qcow2"
    qemu-img convert -f qcow2 -O qcow2 "${flags[@]}" "$image" "$dest"
    sync "$dest"
    cost=$(( $(tick)-start ))
    chmod 0400 "$dest"
    qemu-img check -f qcow2 "$dest"
    qemu-img compare -f qcow2 -F qcow2 "$image" "$dest"
    printf '{"format":"%s","disk_bytes":%s,"base_bytes":%s,"create_ms":%s}\n' \
       "$format" "$(bytes "$image")" "$(bytes "$dest")" "$cost" | tee -a reports/images.jsonl
done
rm "$image"
sha256sum "$work/plain.qcow2" "$work/zstd.qcow2" > "$work/sums"
mv reports measured
i=0
order=(plain zstd zstd plain)
if [[ $COMPARE == mixed ]]; then
    i=-1
    order=(train plain mixed zstd zstd mixed plain)
fi
for format in "${order[@]}"; do
    i=$((i+1))
    mkdir reports
    base="$work/$format.qcow2"
    trace=()
    if [[ $format == train ]]; then
        base="$work/plain.qcow2"
        training_start=$(tick)
        trace=(-trace "enable=pci_nvme_read,file=$work/train.log")
    fi
    cp "$work/boot.fd" "$work/vars.fd"
    # Evict this read-only image from the host's cache as far as the kernel allows.
    python3 - "$base" <<'PY'
import os, sys
with open(sys.argv[1], "rb") as f:
    os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
PY
    sudo setfacl -m "u:$USER:rw" /dev/kvm
    start=$(tick)
    qemu-img create -q -f qcow2 -F qcow2 -b "$base" "$work/disk.qcow2"
    clone=$(( $(tick)-start ))
    qemu-system-x86_64 "${trace[@]}" -enable-kvm -machine q35 -cpu host -smp 6 -m "${VM_MEMORY:-10G}" -display none \
        -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
        -drive if=pflash,format=raw,file="$work/vars.fd" \
        -drive if=none,id=disk,format=qcow2,discard=unmap,file="$work/disk.qcow2" \
        -device nvme,drive=disk,serial=t3ostest,bootindex=1 \
        -netdev user,id=lan,restrict=on,hostfwd=tcp:127.0.0.1:"$port"-:22 -device virtio-net-pci,netdev=lan \
        -serial file:"$work/serial-$i.log" &
    vm=$!
    deadline=$(( SECONDS+180 ))
    until box 'test -e /var/lib/t3os/done && test ! -e .trial && test "$(hostname)" = t3os-vm' 2>/dev/null; do
        kill -0 "$vm" || fail "image $i stopped"
        (( SECONDS < deadline )) || fail "no login on image $i"
        sleep .25
    done
    login=$(( $(tick)-start ))
    box "echo $i > .trial"
    box 'timeout 180 systemctl is-system-running --wait || systemctl --failed --no-legend'
    if [[ $format == train ]]; then
        box 'test "$(cat /sys/block/nvme0n1/queue/logical_block_size)" = 512'
        box 'python3 -B -' <<'PY'
from pathlib import Path
import tempfile
from guidance import inspect
with tempfile.TemporaryDirectory() as tmp:
    r=inspect(Path(tmp),"stock","normal",None,Path("/etc/t3os/AGENTS.md"))
    assert r["project"]==r["guide"]==r["reference"]==1
PY
        box 'sudo -n sync'
        kill "$vm"
        wait "$vm" || true
        vm=
        rm "$work/disk.qcow2"
        rmdir reports
        start=$(tick)
        python3 -B boot/mixed.py "$work" | tee -a measured/images.jsonl
        dest="$work/mixed.qcow2"
        sync "$dest"
        cost=$(( $(tick)-start ))
        chmod 0400 "$dest"
        qemu-img check -f qcow2 "$dest"
        qemu-img compare -f qcow2 -F qcow2 "$work/plain.qcow2" "$dest"
        sha256sum "$dest" >> "$work/sums"
        printf '{"format":"mixed","base_bytes":%s,"create_ms":%s,"training_ms":%s}\n' \
            "$(bytes "$dest")" "$cost" "$((start-training_start))" | tee -a measured/images.jsonl
        continue
    fi
    box 'python3 - installed' < boot/inventory.py | tee reports/installed.jsonl
    jq -se '.[0].cli==.[1].cli and .[0].packages==.[1].packages and .[0].modules==.[1].modules' \
        measured/original/installed.jsonl reports/installed.jsonl
    source boot/paired.sh
    box "test $i = \"\$(cat .trial)\" && sudo -n sync && sudo -n fstrim -a && sudo -n sync"
    printf '{"format":"%s","trial":%s,"clone_ms":%s,"login_ms":%s,"overlay_bytes":%s}\n' \
        "$format" "$i" "$clone" "$login" "$(bytes "$work/disk.qcow2")" | tee reports/images.jsonl
    kill "$vm"
    wait "$vm" || true
    vm=
    rm "$work/disk.qcow2"
    mv reports "measured/$format-$i"
done
sha256sum -c "$work/sums"
mv measured reports

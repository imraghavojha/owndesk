#!/usr/bin/env bash
# Only on a disposable runner with /dev/kvm and outbound access for Ubuntu packages.
set -euo pipefail
umask 077
export LC_ALL=C
reports="$PWD/reports${2:+/$2}"
mkdir -p "$reports"
repo=$PWD
dir=$(mktemp -d "$RUNNER_TEMP/guests.XXXXXXXX")
cd "$dir"
image="ubuntu-$1-server-cloudimg-amd64.img"
url="https://cloud-images.ubuntu.com/releases/$1/release"
if [[ ${2:-} == minimal ]]; then
    case "$1" in
        24.04) series=noble ;;
        26.04) series=resolute ;;
        *) exit 2 ;;
    esac
    image="ubuntu-$1-minimal-cloudimg-amd64.img"
    url="https://cloud-images.ubuntu.com/minimal/releases/$series/release"
fi
for f in SHA256SUMS SHA256SUMS.gpg "$image"; do
    curl -fsSL --max-time 240 --retry 3 -o "$f" "$url/$f"
done
gpgv --keyring /usr/share/keyrings/ubuntu-cloudimage-keyring.gpg SHA256SUMS.gpg SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS
{
    sha256sum "$image"
    stat -c 'download_bytes %s' "$image"
    cd "$repo/boot"
    sha256sum owndesk.yaml
    qemu-system-x86_64 --version | head -1
    uname -srmo
} | tee "$reports/host.txt"
# Extract only the published base list. Do not run the T3 OS installer.
sed -n '/^base_packages=(/,/)/p' "$repo/reference/stick/root/usr/local/lib/t3os/packages.sh" |
    sed 's/^base_packages=(//; s/)$//' | xargs -n1 printf '  - %s\n' > base-list
grep -qx '  - build-essential' base-list
ssh-keygen -q -t ed25519 -N '' -C guest -f "$dir/client"
python3 - "$repo/boot/owndesk.yaml" <<'PY' > expected
import hashlib, sys, yaml
for f in yaml.safe_load(open(sys.argv[1]))['write_files']:
    print(hashlib.sha256(f['content'].encode()).hexdigest(), f['path'], sep='  ')
PY
stop_guest() {
    if [[ -n ${pid:-} ]]; then
        kill -TERM "$pid" 2>/dev/null || true
        wait "$pid" || true
        pid=
    fi
}
trap stop_guest EXIT
if [[ ${EXPERIMENT:-} == offline ]]; then
    offline=true
    EXPERIMENT=packed
fi
if [[ ${EXPERIMENT:-} == packed || ${EXPERIMENT:-} == factory ]]; then
    source "$repo/boot/template.sh"
    if [[ $EXPERIMENT == factory ]]; then
        prepared_only=true
        EXPERIMENT=packed
    fi
    image=ready.img
fi
if [[ ${EXPERIMENT:-} == workersvm || ${EXPERIMENT:-} == packed ]]; then
    source "$repo/boot/workers.sh"
    exit
fi
if [[ ${EXPERIMENT:-} == linger ]]; then
    source "$repo/boot/linger.sh"
    exit
fi
if [[ ${EXPERIMENT:-} == team ]]; then
    source "$repo/boot/team.sh"
    exit
fi
if [[ ${EXPERIMENT:-} == stages || ${EXPERIMENT:-} == selection || ${EXPERIMENT:-} == extract || ${EXPERIMENT:-} == paths ]]; then
    source "$repo/boot/stages.sh"
    exit
fi
if [[ ${EXPERIMENT:-} == links || ${EXPERIMENT:-} == sshvm ]]; then
    source "$repo/boot/links.sh"
    exit
fi
if [[ ${EXPERIMENT:-} == branches || ${EXPERIMENT:-} == handoff ]]; then
    source "$repo/boot/branches.sh"
    exit
fi
profiles=(base own t3base)
key=$dir/client
template=false
if [[ ${EXPERIMENT:-} == template || ${EXPERIMENT:-} == sparsevm ]]; then
    template=true
    source "$repo/boot/template.sh"
fi
if [[ ${EXPERIMENT:-} == metadata ]]; then profiles=(own lists nocache lean t3base); fi
for profile in "${profiles[@]}"; do
    kind=$profile
    case ${EXPERIMENT:-} in
        limits) [[ $profile != t3base ]] || continue ;;
        clients|coverage|provision) [[ $profile != base ]] || continue ;;
        project|logout|ready|memory|named|discovery|confirm|waiting|packages) [[ $profile == own ]] || continue ;;
    esac
    [[ $profile != t3base || $1 == 26.04 ]] || continue
    case $profile in
        base) printf '#cloud-config\npackage_update: true\n' > user-data ;;
        own|lists|nocache|lean|stock-*|ready-*)
            kind=own
            cp "$repo/boot/owndesk.yaml" user-data
            if $template; then
                template_instance
            elif [[ $profile != own ]]; then
                {
                    echo '  - path: /etc/apt/apt.conf.d/54experiment'
                    echo '    content: |'
                    if [[ $profile != nocache ]]; then
                        echo '      Acquire::IndexTargets::deb::Packages::KeepCompressed "true";'
                    fi
                    if [[ $profile != lists ]]; then
                        echo '      Dir::Cache::pkgcache "";'
                        echo '      Dir::Cache::srcpkgcache "";'
                    fi
                } >> user-data
            fi
            ;;
        t3base)
            # Use apt directly, as firstboot does. Cloud-init's packages module also
            # checks the installed name and rejected the dnsutils name on 26.04.
            {
                printf '#cloud-config\npackage_update: true\nruncmd:\n  - [env, DEBIAN_FRONTEND=noninteractive, apt-get, -y, -o, DPkg::Lock::Timeout=600, -o, Dpkg::Options::=--force-confdef, -o, Dpkg::Options::=--force-confold, install'
                while read -r dash name; do
                    [[ $dash == - && $name =~ ^[a-z0-9.+-]+$ ]] || exit 2
                    printf ', %s' "$name"
                done < base-list
                printf ']\n'
            } > user-data
            ;;
    esac
    if [[ ${EXPERIMENT:-} == limits && $profile == base ]]; then
        cp "$repo/boot/control.yaml" user-data
    fi
    printf 'ssh_authorized_keys:\n  - %s\n' "$(cat "$key.pub")" >> user-data
    printf 'instance-id: %s\nlocal-hostname: code-test\n' "$profile" > meta-data
    genisoimage -quiet -output "$profile.iso" -volid cidata -joliet -rock user-data meta-data
    qemu-img create -q -f qcow2 -F qcow2 -b "$dir/$image" "$profile.qcow2" 15G
    sudo setfacl -m "u:$USER:rw" /dev/kvm
    start=$SECONDS
    qemu-system-x86_64 -nodefaults -machine q35,accel=kvm -cpu host -smp 2 -m 3072 -display none -no-reboot \
        -drive file="$profile.qcow2",format=qcow2,if=virtio,discard=unmap,cache=none \
        -drive file="$profile.iso",format=raw,if=virtio,readonly=on -serial file:"$profile.log" \
        -device virtio-rng-pci -netdev user,id=local,hostfwd=tcp:127.0.0.1:22367-:22 \
        -device virtio-net-pci,netdev=local &
    pid=$!
    remote=(ssh -o ConnectTimeout=4 -o LogLevel=ERROR -o BatchMode=yes -o IdentitiesOnly=yes
        -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$dir/known-$profile"
        -i "$key" -p 22367 -l ubuntu 127.0.0.1)
    until "${remote[@]}" true 2>/dev/null; do
        kill -0 "$pid"
        if (( SECONDS - start >= 120 )); then
            echo "SSH timeout on $profile" >&2
            "${remote[@]}" true || true
            grep -Ei 'emergency|failure|failed|error|cloud-init|ssh.service|kernel panic|No bootable device|login:|timeout|timed out|grub|mounted root|read.only' "$profile.log" |
                grep -vE '(^| )(ssh-|AAA|SHA256:|[a-zA-Z0-9+/]{48})' | cut -c1-180 | tail -35 >&2 || :
            exit 1
        fi
        sleep 2
    done
    {
        echo "ssh_ready_s $((SECONDS-start))"
        if ! timeout 780 "${remote[@]}" 'cloud-init status --wait'; then
            "${remote[@]}" 'cloud-init status --long; sudo grep -E "^E:|^Err:|failed|Failed" /var/log/cloud-init-output.log | tail -12' >&2
            exit 1
        fi
        if $template; then ready=$(tick); fi
        echo "initialized_s $((SECONDS-start))"
        if [[ $kind == own ]]; then
            "${remote[@]}" 'sha256sum -c -' < expected
            "${remote[@]}" 'cat > profile.yaml && cloud-init schema -c profile.yaml' < "$repo/boot/owndesk.yaml"
        fi
        "${remote[@]}" 'sync'
        tar -C "$repo" -cf - source | "${remote[@]}" 'tar -xf -'
        if [[ ${EXPERIMENT:-} == metadata || ${EXPERIMENT:-} == packages ]]; then
            "${remote[@]}" "sudo python3 -B - $profile" < "$repo/boot/metadata.py" | tee "$reports/$profile-metadata.jsonl"
        fi
        if [[ ${EXPERIMENT:-} == packages ]]; then
            "${remote[@]}" 'sudo apt-get update -qq -o APT::Update::Error-Mode=any && sudo DEBIAN_FRONTEND=noninteractive apt-get install --reinstall -y -qq file && file source/zlib.h | grep -q text'
            "${remote[@]}" "sudo python3 -B - updated" < "$repo/boot/metadata.py" | tee -a "$reports/$profile-metadata.jsonl"
        fi
        if [[ ${EXPERIMENT:-} == coverage || ${EXPERIMENT:-} == provision || ${EXPERIMENT:-} == metadata || ${EXPERIMENT:-} == packages ]]; then
            awk '{print $2}' base-list | "${remote[@]}" 'cat > base-list'
            rc=0
            "${remote[@]}" "bash -s -- $kind $EXPERIMENT" < "$repo/boot/tools.sh" || rc=$?
            "${remote[@]}" 'cat coverage.jsonl' > "$reports/$profile-tools.jsonl"
            (( rc == 0 )) || exit "$rc"
        fi
        if [[ $profile == t3base ]]; then
            "${remote[@]}" 'command -v dig && dpkg-query -S /usr/bin/dig'
        fi
        "${remote[@]}" "bash -s -- $kind" < "$repo/boot/verify.sh"
        if [[ ${EXPERIMENT:-} == limits || ${EXPERIMENT:-} == confirm ]]; then
            "${remote[@]}" "python3 - $profile" < "$repo/boot/inventory.py" | tee "$reports/$profile-state.jsonl"
            "${remote[@]}" 'sudo DEBIAN_FRONTEND=noninteractive apt-get -qq install -y --no-install-recommends inotify-tools'
            tar -C "$repo" -cf - code boot/watches.py | "${remote[@]}" 'tar -xf -'
            "${remote[@]}" "systemd-run --user --same-dir --wait --collect --quiet --pipe -- python3 -B boot/watches.py $profile" \
                </dev/null | tee "$reports/$profile-watches.jsonl"
        fi
        if [[ ${EXPERIMENT:-} == waiting ]]; then
            tar -C "$repo" -cf - waiting | "${remote[@]}" 'tar -xf -'
            "${remote[@]}" 'systemctl --version | head -1; python3 --version; uname -sr; tail --version | head -1' >> "$reports/host.txt"
            for mode in event tail; do
                "${remote[@]}" "waiting/$mode/tests/owndesk-job.sh"
            done
            "${remote[@]}" 'python3 -B waiting/waiting.py waiting 40' | tee "$reports/waiting.jsonl"
            test "$(wc -l < "$reports/waiting.jsonl")" -eq 120
        fi
        if [[ ${EXPERIMENT:-} == memory ]]; then
            tar -C "$repo" -cf - fmt boot/memory.py | "${remote[@]}" 'tar -xf - && mv boot/memory.py .'
            rc=0
            "${remote[@]}" "bash -s" < "$repo/boot/memory.sh" || rc=$?
            "${remote[@]}" 'cat memory.jsonl' > "$reports/memory.jsonl"
            (( rc == 0 )) || exit "$rc"
        fi
        if [[ ${EXPERIMENT:-} == logout || ${EXPERIMENT:-} == ready || ${EXPERIMENT:-} == named || ${EXPERIMENT:-} == confirm ]]; then
            script=logout
            if [[ $EXPERIMENT == named || $EXPERIMENT == confirm ]]; then script="jobs"; fi
            for mode in stock linger; do
                "${remote[@]}" "bash -s -- start $mode" < "$repo/boot/$script.sh"
                sleep 31
                "${remote[@]}" "bash -s -- check $mode" < "$repo/boot/$script.sh"
            done
        fi
        if [[ ${EXPERIMENT:-} == project ]]; then
            tar -C "$repo" -cf - runner | "${remote[@]}" 'tar -xf -'
            "${remote[@]}" 'bash -s' < "$repo/boot/project.sh"
        fi
        if [[ ${EXPERIMENT:-} == clients || ${EXPERIMENT:-} == ready || ${EXPERIMENT:-} == discovery || ${EXPERIMENT:-} == confirm ]]; then
            tar -C "$repo" -cf - runner | "${remote[@]}" 'tar -xf -'
            "${remote[@]}" "bash -s -- $profile $EXPERIMENT" < "$repo/boot/client.sh"
            if [[ $EXPERIMENT == discovery ]]; then
                "${remote[@]}" 'cat guidance.jsonl' > "$reports/guidance.jsonl"
            else
                "${remote[@]}" 'cat sessions.jsonl' > "$reports/$profile.jsonl"
            fi
        fi
        "${remote[@]}" 'sync'
        if $template; then
            verified=$(tick)
            template_verify
        fi
    } 2>&1 | tee "$reports/$profile.txt"
    stop_guest
done
if $template; then template_done; fi

#!/usr/bin/env bash
# Download a signed Ubuntu Minimal image. Optionally stage the coding packages once.
set -euo pipefail
umask 077
prepare=false
if [[ ${1:-} == --prepare ]]; then prepare=true; shift; fi
setup=()
if $prepare && [[ $# == 3 ]]; then
    script=$(realpath -e -- "$3")
    setup=(--run "$script")
    set -- "$1" "$2"
fi
if [[ $# != 2 || ( $1 != 24.04 && $1 != 26.04 ) ]]; then
    echo "Usage: ubuntu.sh 24.04|26.04 NEW_DIRECTORY" >&2
    echo "       ubuntu.sh --prepare 24.04|26.04 NEW_DIRECTORY [SETUP_SCRIPT]" >&2
    exit 2
fi
series=noble
if [[ $1 == 26.04 ]]; then series=resolute; fi
url="https://cloud-images.ubuntu.com/minimal/releases/$series/release"
image="ubuntu-$1-minimal-cloudimg-amd64.img"
profile=$(realpath -- "$(dirname -- "$0")/cloud-init.sh")
mkdir -- "$2"
cd -- "$(realpath -e -- "$2")"
for file in SHA256SUMS SHA256SUMS.gpg "$image"; do
    curl -fsSL --retry 3 -o "$file" "$url/$file"
done
gpgv --keyring /usr/share/keyrings/ubuntu-cloudimage-keyring.gpg SHA256SUMS.gpg SHA256SUMS
sha256sum --ignore-missing -c SHA256SUMS
chmod 400 "$image"
if $prepare; then
    "$profile" --preinstall > preinstall.sh
    qemu-img create -q -f qcow2 -F qcow2 -b "$PWD/$image" stage.qcow2
    virt-customize --format qcow2 -a stage.qcow2 --run preinstall.sh "${setup[@]}" --truncate /etc/machine-id --no-logfile
    virt-sparsify --in-place --format qcow2 stage.qcow2
    qemu-img convert -f qcow2 -O qcow2 -c -o compression_type=zstd stage.qcow2 prepared.img
    qemu-img compare -f qcow2 -F qcow2 stage.qcow2 prepared.img
    chmod 400 prepared.img
    rm -f -- stage.qcow2 preinstall.sh "$image"
    image=prepared.img
fi
mv -- "$image" base.qcow2
printf 'Ready for tools/worker.sh: %q\n' "$PWD/base.qcow2"

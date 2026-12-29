#!/usr/bin/env bash
# Compare an installer-only change on a disposable worker. Use only the verified release.
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted ]]
source_file="$PWD/t3os/stick/.cache/t3os-packages.squashfs"
(cd t3os/stick/.cache && sha256sum -c ../layer.sha256)
scratch=$(mktemp -d "$RUNNER_TEMP/layer.XXXXXXXX")
trap 'sudo rm -rf --one-file-system -- "$scratch"' EXIT
out="$PWD/alternate.squashfs"
test ! -e "$out"
tick() { date +%s%3N; }
inspect() {
    local file=$1 tree=$2
    unsquashfs -s "$file"
    sudo unsquashfs -no-progress -strict-errors -processors 4 -d "$tree" "$file"
}
inspect "$source_file" "$scratch/stock"
start=$(tick)
sudo mksquashfs "$scratch/stock" "$out" -noappend -no-progress -comp zstd \
    -Xcompression-level 19 -b 1M -mem 1G -processors 4
sudo chown "$(id -u):$(id -g)" "$out"
sync "$out"
build=$(( $(tick) - start ))
inspect "$out" "$scratch/alternate"
for order in 'stock alternate' 'alternate stock'; do
    read -r first second <<< "$order"
    changes=$(sudo rsync -aHAXnci --numeric-ids --delete "$scratch/$first/" "$scratch/$second/")
    if [[ $changes ]]; then
        head <<< "$changes" >&2
        exit 1
    fi
done
files=$(sudo find "$scratch/stock" -type f -printf . | wc -c)
entries=$(sudo find "$scratch/stock" -printf . | wc -c)
(( files > 10000 ))
printf '{"stock_bytes":%s,"alternate_bytes":%s,"alternate_build_ms":%s,"files":%s,"entries":%s,"stock_sha256":"%s","alternate_sha256":"%s"}\n' \
    "$(stat -c %s "$source_file")" "$(stat -c %s "$out")" "$build" "$files" "$entries" \
    "$(sha256sum "$source_file" | cut -c1-64)" "$(sha256sum "$out" | cut -c1-64)" | tee reports/layer.jsonl
for trial in 1 2 3 4; do
    order=(stock alternate)
    if (( trial % 2 == 0 )); then order=(alternate stock); fi
    for arm in "${order[@]}"; do
        file=$source_file
        if [[ $arm == alternate ]]; then file=$out; fi
        # Extract all files to a new directory. Report time through filesystem sync.
        start=$(tick)
        sudo unsquashfs -no-progress -strict-errors -processors 4 -d "$scratch/test" "$file" > /dev/null
        sync -f "$scratch"
        elapsed=$(( $(tick) - start ))
        printf '{"trial":%d,"arm":"%s","extract_ms":%d}\n' "$trial" "$arm" "$elapsed" | tee -a reports/layer.jsonl
        sudo rm -rf --one-file-system -- "$scratch/test"
    done
done

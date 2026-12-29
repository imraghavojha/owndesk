#!/usr/bin/env bash
# Run only inside the isolated QEMU guest launched by boot.sh.
set -euo pipefail
[[ $(hostname) == code-test ]]
systemd-detect-virt --vm --quiet
[[ -f /run/cloud-init/instance-data.json && -d fmt/.git && ! -e guest.swap ]]
test "$(git -C fmt rev-parse HEAD)" = 40626af88bd7df9a5fb80be7b25ac85b122d6c21
test "$(wc -l </proc/swaps)" -eq 1
z=/sys/module/zswap/parameters
old=$(cat "$z/enabled")
uname -r
echo "zswap_default $old"
for f in compressor zpool max_pool_percent; do
    if [[ -r $z/$f ]]; then echo "$f $(cat "$z/$f")"; fi
done
sudo DEBIAN_FRONTEND=noninteractive apt-get install --no-install-recommends -y -qq cmake ninja-build
g++ --version | head -1
cmake --version | head -1
for n in 0 1 2 3; do
    cmake -S fmt -B "build-$n" -G Ninja -DCMAKE_BUILD_TYPE=Release > configure.log
done

# A newly allocated swap file on the disposable overlay. No existing swap or
# filesystems are touched. Each trial starts with an empty swap cache.
umask 077
dd if=/dev/zero of=guest.swap bs=1M count=2048 status=none
sudo chown root:root guest.swap
sudo mkswap guest.swap
cleanup() {
    sudo swapoff "$PWD/guest.swap" 2>/dev/null || true
    echo "$old" | sudo tee "$z/enabled" >/dev/null
    rm -f guest.swap
}
trap cleanup EXIT
: > memory.jsonl
trial() {
    local block=$1 mode=$2 limit=$3 enabled=0
    if [[ $mode == compressed ]]; then enabled=1; fi
    echo "$enabled" | sudo tee "$z/enabled" >/dev/null
    sudo swapon "$PWD/guest.swap"
    for n in 0 1 2 3; do ninja -C "build-$n" -t clean >/dev/null; done
    sync
    local started=$SECONDS clock rc=0 oom=0
    clock=$(date +%s)
    # Keep the result file owned by the login user.
    # shellcheck disable=SC2024
    sudo systemd-run --wait --pipe --collect --uid="$(id -u)" --gid="$(id -g)" \
        --working-directory="$PWD" -p PrivateNetwork=yes -p "MemoryMax=${limit}M" -p MemorySwapMax=2G \
        -- /usr/bin/python3 -B memory.py "$mode" "$block" "$limit" </dev/null > sample || rc=$?
    if ((rc)); then
        sudo journalctl -k -o cat --since="@$clock" --no-pager |
            grep -Ei 'oom.kill|out of memory|killed process' | tee oom.log || true
        sudo journalctl -u systemd-oomd -o cat --since="@$clock" --no-pager || true
        if grep -qi 'killed process' oom.log; then oom=1; fi
        jq -cn --arg mode "$mode" --argjson b "$block" --argjson l "$limit" --argjson t "$((SECONDS-started))" \
            --argjson code "$rc" --argjson oom "$oom" \
            '{block:$b,mode:$mode,limit_mib:$l,verified:false,exit:$code,elapsed:$t,kernel_kill:($oom==1)}' > sample
    fi
    jq -ce . sample | tee -a memory.jsonl | jq -c '[.block,.mode,.limit_mib,.verified,.exit,.first,.last,.cpu,.peak,.swap,.zswap,.p90_ms]'
    sudo swapoff "$PWD/guest.swap"
}

trial 0 parallel 2304
trial 0 lock 2304
block=0
while read -r modes; do
    ((++block))
    for mode in $modes; do trial "$block" "$mode" 1536; done
done <<'ORDERS'
parallel compressed lock single
compressed single parallel lock
single lock compressed parallel
lock parallel single compressed
ORDERS
trial 5 lock 2304
trial 5 parallel 2304
jq -es '. as $rows | length == 20 and all(.verified and (.clients|length) == 4)
    and ([.[].clients[].passed]|unique|length)==1
    and all(range(4); . as $i | $rows | [.[].clients[$i].sha256]|unique|length == 1)' memory.jsonl

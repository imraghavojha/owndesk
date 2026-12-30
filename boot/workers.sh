#!/usr/bin/env bash
# Two real workers built from one project disk. Sourced by boot.sh on hosted Linux.
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && $PWD == "$RUNNER_TEMP"/guests.* ]]
if [[ $EXPERIMENT == workersvm ]]; then
    install -m 755 "$repo/boot/worker.sh" "$repo/focused/tools/worker.sh"
    chmod 400 "$image"
    sha256sum "$image" > roots
fi
result="$reports/workers.jsonl"
tick() { date +%s%3N; }
size() { du -B1 "$1" | cut -f1; }
run() { ssh -F ssh.conf -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=4 worker "$@"; }
worker() (
    set -euo pipefail
    name=$1
    port=$2
    extra=()
    if [[ $name == cold* ]]; then
        image=$stock
    elif [[ $name != seed ]]; then
        extra=(seed/project.qcow2)
    fi
    start=$(tick)
    launcher=worker.sh
    if [[ $name == old* ]]; then launcher=old-worker.sh; fi
    "$repo/focused/tools/$launcher" "$image" "$name" "$port" "${extra[@]}"
    cd "$name"
    if [[ $name == isolated* ]]; then
        sed -i 's/user,id=net,hostfwd=/user,id=net,restrict=on,hostfwd=/' start
        grep -q restrict=on start
        # Only a local address exists on this LAN. There is no gateway or DNS.
        cat > network-config <<'YAML'
version: 2
ethernets:
  local:
    match: {name: "e*"}
    addresses: [10.0.2.15/24]
    optional: true
YAML
        genisoimage -quiet -output seed.iso -volid cidata -joliet -rock user-data meta-data network-config
    fi
    born=$(tick)
    stat -c '%a' . | grep -qx 700
    stat -c '%a' key | grep -qx 600
    sh -n start
    sudo setfacl -m "u:$USER:rw" /dev/kvm
    ./start &
    pid=$!
    trap stop_guest EXIT
    limit=$((SECONDS + 150))
    until run true 2>/dev/null; do
        kill -0 "$pid"
        if (( SECONDS > limit )); then echo "No SSH for $name" >&2; exit 1; fi
        sleep 1
    done
    if ! timeout 540 ssh -F ssh.conf worker 'cloud-init status --wait'; then
        run 'cloud-init status --long; sudo grep -E "^E:|^Err:|failed|Failed" /var/log/cloud-init-output.log | tail -12' >&2
        exit 1
    fi
    ready=$(tick)
    run 'mountpoint -q /work && test -w /work && test -x /usr/local/bin/owndesk'
    run 'cat > profile.yaml && cloud-init schema -c profile.yaml' < user-data
    run 'cat /etc/machine-id /etc/ssh/ssh_host_ed25519_key.pub .ssh/authorized_keys' > ids
    test "$(wc -l < ids)" == 3
    grep -Fxq "$(cat key.pub)" ids
    if [[ $EXPERIMENT == packed ]]; then
        tar -C "$repo" -cf - runner boot/worker_client.py | run 'tar -xf - && mv boot/worker_client.py runner/'
    fi
    if [[ $name == seed || $name == cold* ]]; then
        tar -C "$repo" -cf - source reference | run 'tar -C /work -xf -'
        run 'bash -seu' <<'SH'
cd /work
test -z "$(git -C source status --porcelain)"
test -z "$(git -C reference status --porcelain)"
python -m venv env
cd source
./configure > /dev/null
make -sj2 all > /dev/null
sha256sum libz.a > /work/original
SH
        if [[ $EXPERIMENT == packed ]]; then
            run 'CODEX_INSTALL_DIR=/work/bin CODEX_HOME=/work/tools CODEX_NON_INTERACTIVE=1 CODEX_RELEASE=0.180.0 sh runner/install.sh </dev/null'
        fi
    elif [[ $EXPERIMENT == workersvm ]]; then
        run 'test ! -e /work/task && test ! -e .codex'
        tar -C "$repo" -cf - runner/install.sh | run 'tar -xf -'
        run 'CODEX_NON_INTERACTIVE=1 CODEX_RELEASE=0.180.0 sh runner/install.sh </dev/null'
    fi
    prepared=$(tick)
    run "bash -s -- $name $EXPERIMENT" <<'SH'
set -euo pipefail
cd /work
env/bin/pip --version | grep -F /work/env/
env/bin/python reference/tests/test_desktop_mcp.py
cd source
sha256sum -c /work/original
grep -q 'insufficient memory' zutil.c
git diff --exit-code -- zutil.c
if [[ $1 != seed && $2 == packed ]]; then
    test ! -e /work/task && test ! -e "$HOME/.codex" && test ! -e /work/tools/auth.json
    export PATH="/work/bin:$PATH"
    python -B "$HOME/runner/worker_client.py" "$1"
    git add zutil.c
    agent-check --patch HEAD -j 1 "git diff --cached --check" './configure > build.log && make -sj2 test test64 >> build.log && test "$(grep -c "test OK" build.log)" = 3' > /work/change
    echo "$1" > /work/task
elif [[ $1 != seed ]]; then
    "$HOME/.local/bin/codex" sandbox -c 'sandbox_mode="workspace-write"' -- bash -ec '
        test ! -w .git
        test ! -w /work
        sed -i "s/insufficient memory/diagnostic $1/" zutil.c
        grep -q "diagnostic $1" zutil.c
        agent-check "git diff --check" "git fsck --no-progress"
    ' -- "$1"
    git add zutil.c
    git diff --cached --binary HEAD > /work/change
    echo "$1" > /work/task
fi
if [[ $1 == seed || $2 != packed ]]; then make -sj2 test test64 > test.log; fi
test "$(grep -c "test OK" test.log)" = 3
if [[ $1 != seed ]]; then
    if sha256sum -c /work/original >/dev/null 2>&1; then exit 1; fi
    grep -aFq "diagnostic $1" libz.a
fi
SH
    verified=$(tick)
    if [[ $name != seed ]]; then
        run 'cat /work/change' > change
        grep -q "^+.*diagnostic $name" change
        git -C "$repo/source" apply --check "$PWD/change"
    fi
    if [[ ${offline:-false} == true ]]; then
        run 'set -eu; sudo apt-get check -qq >&2; test -z "$(dpkg --audit)"; dpkg-query -W | sha256sum' > packages
        if [[ $name == cold* || $name == old* ]]; then
            run 'sudo grep -Eq "^(Hit|Get):[0-9]+" /var/log/cloud-init-output.log'
        else
            run '! sudo grep -Eq "^(Hit|Get):[0-9]+" /var/log/cloud-init-output.log'
        fi
        if [[ $name == isolated* ]]; then
            run 'command -v curl >/dev/null &&
                ! grep -Eq "^[^[:space:]]+[[:space:]]+00000000[[:space:]]" /proc/net/route &&
                ! curl -sI --max-time 3 https://archive.ubuntu.com/'
        fi
    fi
    run 'sync && sudo umount /work'
    stop_guest
    trap - EXIT
    qemu-img check project.qcow2
    printf '{"name":"%s","create_ms":%d,"ready_ms":%d,"setup_ms":%d,"tests_ms":%d,"system_bytes":%s,"project_bytes":%s}\n' \
        "$name" "$((born-start))" "$((ready-start))" "$((prepared-ready))" "$((verified-prepared))" \
        "$(size system.qcow2)" "$(size project.qcow2)" > stats
)
worker seed 22345
chmod 400 seed/project.qcow2
sha256sum seed/project.qcow2 >> roots
names=(seed)
pair() {
    local a b rc=0
    worker "$1" 22346 &
    a=$!
    worker "$2" 22347 &
    b=$!
    wait "$a" || rc=1
    wait "$b" || rc=1
    (( rc == 0 )) || exit "$rc"
    if cmp -s "$1/change" "$2/change"; then exit 1; fi
    names+=("$1" "$2")
}
if [[ ${offline:-false} == true ]]; then
    pair warm1 warm2
    pair old1 old2
    pair old3 old4
    pair warm3 warm4
    pair isolated1 isolated2
    pair cold1 cold2
    cat "${names[@]/%//packages}" | tee "$reports/packages.txt"
    [[ $(sort -u "$reports/packages.txt" | wc -l) == 1 ]]
elif [[ $EXPERIMENT == packed ]]; then
    pair warm1 warm2
    if [[ ${prepared_only:-false} != true ]]; then
        pair cold1 cold2
        pair cold3 cold4
        pair warm3 warm4
    fi
else
    pair first second
fi
sha256sum -c roots
for n in 1 2 3; do
    count=$(for f in "${names[@]}"; do sed -n "${n}p" "$f/ids"; done | sort -u | wc -l)
    [[ $count == "${#names[@]}" ]]
done
cat "${names[@]/%//stats}" | tee "$result"
echo 'Verified unique identities, isolated edits, fresh sandbox, C build, Python environment and both patches'

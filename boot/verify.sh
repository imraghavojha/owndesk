#!/usr/bin/env bash
# Executed as the unprivileged login user in a disposable guest.
set -euo pipefail
test "$(id -u)" -ne 0
cloud-init --version
. /etc/os-release
printf 'os %s %s\n' "$ID" "$VERSION_ID"
uname -r
printf 'root_used_bytes '; df -B1 --output=used / | tail -1
printf 'packages '; dpkg-query -W -f='${db:Status-Status}\n' | grep -cx installed
printf 'installed_kib '; dpkg-query -W -f='${db:Status-Status} ${Installed-Size}\n' | awk '$1=="installed" {s+=$2} END {print s}'
printf 'available_kib '; awk '/^MemAvailable:/ {print $2}' /proc/meminfo
printf 'active_services '; systemctl list-units --type service --state running --no-legend | wc -l
if [[ $1 == base ]]; then exit; fi
for cmd in bash git curl jq gcc g++ make python3 python rg sqlite3 time tmux unzip; do command -v "$cmd"; done
if [[ $1 == t3base ]]; then
    for cmd in gh git-lfs fdfind btop bc file go ffmpeg dig; do command -v "$cmd"; done
    gh --version
    git lfs version
    python3 -c 'from PIL import Image; assert Image.new("L",(2,2),42).tobytes()==bytes([42])*4'
    printf 'package main\nimport "fmt"\nfunc main(){fmt.Println(6 * 7)}\n' > main.go
    GOTOOLCHAIN=local GOPROXY=off go run main.go | grep -qx 42
    echo extended_verified
fi
python -m venv venv
venv/bin/python -c 'import sqlite3,sys; assert sys.prefix != sys.base_prefix; print(sqlite3.sqlite_version)'
git -C source rev-parse HEAD | grep -x '51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf'
test -z "$(git -C source status --porcelain)"
cd source
rg -q 'deflateInit' zlib.h
if [[ $1 == own ]]; then
    agent-capacity
    agent-check -j 2 'git diff --exit-code' 'rg -q deflateInit zlib.h'
    status=0
    agent-check 'echo missing-test; exit 7' > ../failure || status=$?
    test "$status" -eq 1
    grep -Fx 'missing-test' ../failure
    if command -v agent-work >/dev/null; then
        agent-work <<'REQUESTS' | jq -es 'length == 4 and .[0].result.serverInfo.name=="agent-work" and .[1].result.content[0].text=="exit 0\nzlib.h\n" and .[2].result.isError==false and .[3].result.content[0].text=="42\n"'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"shell","arguments":{"code":"git ls-files zlib.h"}}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"python","arguments":{"code":"a=6"}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"python","arguments":{"code":"print(a*7)"}}}
REQUESTS
    else
        test "$(agent-capacity jobs)" -eq "$(nproc)"
        agent-check 'git diff --exit-code' 'rg -q deflateInit zlib.h'
        systemd-run --user --scope --quiet --collect -p CPUQuota=50% -- bash -ec '
            test "$(agent-capacity jobs)" = 1
            agent-check "git fsck --no-progress" "git diff --exit-code"'
    fi
fi
/usr/bin/time -f 'configure_build_test_s %e cpu_user %U cpu_system %S max_rss_kib %M' \
    bash -ec './configure && make -j2 && make test' > ../build.log
grep -E 'test|PASS|OK' ../build.log | tail -7
./minigzip -c < zlib.h | gzip -dc | cmp - zlib.h
sqlite3 :memory: 'select sum(x) from (select 12 x union all select 30);' | grep -qx 42
echo 'verified'

#!/usr/bin/env bash
# Inventory before any size-changing builds. All guest package installs are disposable.
set -euo pipefail
[[ $1 == own || $1 == t3base ]]
[[ $(hostname) == code-test ]]
systemd-detect-virt --vm --quiet
mapfile -t base < base-list
for p in "${base[@]}"; do [[ $p =~ ^[a-z0-9.+-]+$ ]] || exit 2; done
((${#base[@]} >= 25))
: > coverage.jsonl
measure() {
    sync
    python3 -B - "$1" <<'PY' | tee -a coverage.jsonl
import importlib.util, json, os, shutil, subprocess, sys
def output(*cmd):
    return subprocess.check_output(cmd,text=True).strip()
tools = """git gh git-lfs curl wget jq rg fdfind tmux btop gcc g++ make python pip
           unzip bc file column dig time xvfb-run xauth hyperfine convert magick sqlite3
           go avahi-daemon iw ffmpeg ffprobe ps ss ssh tar gzip patch shellcheck
           node npm pnpm bun uv bwrap codex claude agent-check agent-capacity owndesk-job""".split()
names = "json pathlib sqlite3 re bs4 PIL requests playwright pip venv".split()
pkgs = output("dpkg-query","-W","-f=${db:Status-Status} ${Installed-Size}\\n")
sizes = [int(p.partition(" ")[2] or 0) for p in pkgs.splitlines() if p.split()[0] == "installed"]
print(json.dumps(dict(stage=sys.argv[1], release=os.uname().release,
      root_bytes=int(output("df","-B1","--output=used","/").splitlines()[-1]),
      installed_kib=sum(sizes), packages=len(sizes),
      cli=[p for p in tools if shutil.which(p)], modules=[m for m in names if importlib.util.find_spec(m)])))
PY
}

install() {
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -qq -y --no-install-recommends "$@"
}

measure "$1"
if [[ $1 == own ]]; then
    if [[ ${2:-} == provision ]]; then
        file source/zlib.h | grep -q text
        git -C source log -1 --pretty=%H | grep -qx '51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf'
        python -m venv --without-pip trial-venv
        trial-venv/bin/python -c 'import json, pathlib, sqlite3, venv, ssl'
        flock "$(git -C source rev-parse --path-format=absolute --git-common-dir)" true
        for command in ssh scp flock xargs tar patch bwrap; do command -v "$command"; done
        echo provision_verified
    else
        install python3-bs4 python3-pil python3-requests
    fi
    python3 -B - <<'PY'
import requests, bs4
from PIL import Image
assert requests.Request("GET","https://example.org",params={"p":"2"}).prepare().url == "https://example.org/?p=2"
assert bs4.BeautifulSoup("<p>OK</p>", "html.parser").p.get_text()=="OK"
assert Image.frombytes("L",(1,1),b"\x2a").getpixel((0,0))==42
PY
    measure analysis
    install git-lfs gh fd-find file shellcheck procps iproute2
    fdfind -t f '^zlib[.]h$' source | grep -Fx source/zlib.h
    shellcheck -s bash - <<< 'printf "%s\\n" checked'
    file source/zlib.h | grep -q 'text'
    ps -p "$$" -o pid= | grep -q .
    ss -ltn >/dev/null
    measure cli
    install "${base[@]}"
    measure full
fi

# Verify the same extended tasks on both package sets.
git lfs version
gh --version
python3 -m pip --version
python3 -B -c 'from PIL import Image; assert Image.frombytes("L",(1,1),b"\x2a").getpixel((0,0))==42'
printf '2^10\n' | bc | grep -qx 1024
printf 'a,b\nc,d\n' | column -ts , | grep -q 'c'
ffmpeg -nostdin -hide_banner -loglevel error -f lavfi -i anullsrc -t 0.1 -f null -
if command -v magick; then magick -version | sed -n 1p; else convert -version | sed -n 1p; fi
for tool in wget btop dig xvfb-run xauth hyperfine avahi-daemon iw; do command -v "$tool"; done
printf 'package main\nimport "fmt"\nfunc main(){fmt.Println(6*7)}\n' > trial.go
GOTOOLCHAIN=local GOPROXY=off go run trial.go | grep -qx 42
echo "tool_checks $1"

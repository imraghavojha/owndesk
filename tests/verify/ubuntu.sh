#!/usr/bin/env bash
# Entry point for a fresh disposable Ubuntu VM. Never reuse a login or a home.
set -euo pipefail
cd -- "$(dirname -- "$0")/../.."
# shellcheck source=/dev/null
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 && $UID != 0 && $(cat /proc/1/comm) == systemd ]]
[[ -e /sys/fs/cgroup/cgroup.controllers ]]
account=odverify
if id "$account" &>/dev/null || [[ -e /home/$account ]]; then
    echo 'Refusing to use an existing account. Start on a fresh VM.' >&2
    exit 1
fi
case ${1:-installed} in fast|installed|isolation|profiles|gui|tasks|faults|soak|transfers|extended|baseline|pair|compare|profile|web|pressure|reclaim|budget|endurance|first|first-pressure|agents) ;; *) exit 2 ;; esac
if [[ ${1:-} == agents ]]; then python3 -I tests/verify/provider.py check; fi
control=${5:-optimized}
[[ $control == optimized || $control == main ]]
if [[ $control == main && ${1:-installed} == agents ]]; then exit 2; fi
order=${4:-original}
[[ $order == original || $order == candidate ]]
task=${2:-suite}
seed=${3:-17}
[[ $seed =~ ^[0-9]{1,9}$ ]]
case $task in
    suite) ;;
    form|calculator|unicode|multi|recovery|office) [[ ${1:-} == gui ]] ;;
    *) exit 2 ;;
esac
desktop=()
if [[ ${1:-installed} != fast ]]; then
    desktop=(xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar
             tigervnc-standalone-server novnc websockify iproute2
             imagemagick ffmpeg galculator mousepad
             libreoffice-calc libreoffice-gtk3 fonts-liberation fonts-noto-cjk poppler-utils)
fi
# Runner images include unrelated third-party package feeds. Use the signed Ubuntu archive only.
sources=/etc/apt/sources.list.d/ubuntu.sources
if [[ ! -s $sources ]]; then sources=/etc/apt/sources.list; fi
apt=(sudo apt-get -o "Dir::Etc::sourcelist=$sources" -o Dir::Etc::sourceparts=- -o Acquire::Retries=3)
"${apt[@]}" update -qq
"${apt[@]}" install -y -qq --no-install-recommends \
    cargo rustc shellcheck dconf-cli xvfb openbox xdotool wmctrl dbus-user-session dbus-daemon libglib2.0-bin at-spi2-core \
    xauth xclip x11-utils x11-xserver-utils libxres1 scrot \
    python3-venv python3-pip libatomic1 python3-tk python3-dbus python3-gi gir1.2-gtk-3.0 gir1.2-atspi-2.0 "${desktop[@]}"
sudo useradd -m -s /bin/bash "$account"
uid=$(id -u "$account")
home=/home/$account
# Per-user journals are available only with persistent storage.
sudo mkdir -p /var/log/journal
sudo systemd-tmpfiles --create --prefix /var/log/journal
sudo journalctl --flush
sudo loginctl enable-linger "$account"
sudo systemctl start "user@$uid.service"
as_user=(sudo -u "$account" env -i HOME="$home" USER="$account" LOGNAME="$account" PATH=/usr/bin:/bin
         LANG=C.UTF-8 XDG_RUNTIME_DIR="/run/user/$uid" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus")
# Ship the exact source tested. Exclude the runner environment and local Git config.
tools/source-bundle.sh release
revision=$(git rev-parse HEAD)
[[ $(cat release/COMMIT) == "$revision" ]]
(cd release && sha256sum -c -- *.sha256)
"${as_user[@]}" tee "$home/source.bundle" < "release/owndesk-$(cat VERSION).bundle" >/dev/null
# The dedicated user cannot traverse the runner's private checkout.
"${as_user[@]}" git -C "$home" clone --quiet "$home/source.bundle" "$home/src"
"${as_user[@]}" git -C "$home/src" fsck --strict --full
"${as_user[@]}" git -C "$home/src" checkout -q --detach "$revision"
if [[ ${1:-installed} == fast ]]; then
    capacity=$(sudo systemd-run --quiet --wait --pipe --collect --uid="$uid" --working-directory="$home/src" \
        -p CPUQuota=125% -p MemoryHigh=192M -p MemoryMax=256M -- "$home/src/bin/agent-capacity")
    echo "$capacity"
    jobs=$(sudo systemd-run --quiet --wait --pipe --collect --uid="$uid" --working-directory="$home/src" \
        -p CPUQuota=50% -- "$home/src/bin/agent-capacity" jobs)
    [[ $jobs == 1 ]]
    "${as_user[@]}" "$home/src/tests/owndesk-job.sh"
    [[ $capacity == *'quota 1.25 cores'* && $capacity == *'/192 MiB'* && $capacity == *'/256 MiB'* ]]
fi
checkout=$PWD
cd /
"${as_user[@]}" id
"${as_user[@]}" mkdir -p "$home/.config/systemd/user"
"${as_user[@]}" tee "$home/.config/systemd/user/verify.service" >/dev/null <<UNIT
[Service]
Type=oneshot
WorkingDirectory=$home/src
Environment=LANG=C.UTF-8 PATH=/usr/bin:/bin HOME=$home XDG_RUNTIME_DIR=/run/user/$uid DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus
# Some hosted images export the runner's XDG paths through the user manager.
Environment=XDG_CONFIG_HOME=$home/.config XDG_CACHE_HOME=$home/.cache XDG_DATA_HOME=$home/.local/share XDG_STATE_HOME=$home/.local/state
ExecStart=$home/src/tests/verify/inside.sh ${1:-installed} $revision $task $seed $order $control
StandardOutput=append:$home/verify.log
StandardError=inherit
UNIT
"${as_user[@]}" systemctl --user daemon-reload
result=0
case ${1:-installed} in
    baseline|pair|compare|profile|web|pressure|reclaim|budget|endurance|first|first-pressure|agents|isolation|gui|tasks|soak|transfers)
        cpus=$(lscpu -p=CPU,CORE | awk -F, '!/^#/ && !seen[$2]++ && n<2 {a[n++]=$1} END {if(n!=2) exit 1; print a[0] "," a[1]}')
        sudo systemctl set-property --runtime "user-$uid.slice" "AllowedCPUs=$cpus" CPUQuota=200%
        if [[ $1 == transfers || $1 == soak || $1 == isolation || $1 == gui || $1 == tasks ]]; then
            "${as_user[@]}" systemctl --user start verify.service || result=$?
        elif [[ $1 == agents ]]; then
            /usr/bin/python3 -I "$checkout/tests/verify/provider.py" || result=$?
        else
            sudo /usr/bin/python3 -I "$checkout/tests/verify/observe.py" || result=$?
        fi ;;
    *) "${as_user[@]}" systemctl --user start verify.service || result=$? ;;
esac
"${as_user[@]}" cat "$home/verify.log"
if [[ ${1:-installed} == installed && $result == 0 ]]; then
    "$checkout/tests/verify/ssh.sh"
fi
if "${as_user[@]}" test -d "$home/results"; then
    mkdir -p "$checkout/reports"
    # Fixed allowlist. Nothing from the user journal, runtime, browser data or evidence directories.
    for name in isolation.json profiles.json upgrade.json rollback.json reinstall.json faults.json soak.json transfers.json gui.json gui-{0..3}.json metrics.jsonl first.jsonl browser.jsonl profile.jsonl agents.jsonl \
            {form,calculator,unicode,multi,recovery,office}.png; do
        file=$home/results/$name
        if "${as_user[@]}" test -f "$file" && ! "${as_user[@]}" test -L "$file"; then
            "${as_user[@]}" cat "$file" > "$checkout/reports/$name"
        fi
    done
fi
exit "$result"

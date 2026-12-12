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
desktop=()
if [[ ${1:-installed} != fast ]]; then
    desktop=(xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar
             tigervnc-standalone-server novnc websockify iproute2 dconf-cli
             xdotool wmctrl x11-utils imagemagick ffmpeg galculator mousepad
             libreoffice-calc libreoffice-gtk3 fonts-liberation fonts-noto-cjk poppler-utils tesseract-ocr)
fi
sudo apt-get update -qq
sudo apt-get install -y -qq --no-install-recommends \
    shellcheck xvfb dbus-user-session dbus-daemon libglib2.0-bin at-spi2-core xauth xclip x11-xserver-utils scrot \
    python3-venv python3-pip python3-tk python3-gi gir1.2-gtk-3.0 gir1.2-atspi-2.0 "${desktop[@]}"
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
# Copy just committed objects, never the checkout's .git/config, remote credentials or runner environment.
git bundle create - HEAD | "${as_user[@]}" tee "$home/source.bundle" >/dev/null
"${as_user[@]}" git init -q "$home/src"
"${as_user[@]}" git -C "$home/src" fetch -q "$home/source.bundle" HEAD
"${as_user[@]}" git -C "$home/src" checkout -q --detach FETCH_HEAD
revision=$(git rev-parse HEAD)
cd /
"${as_user[@]}" id
sudo stat -c '%A %U %G %n' "/run/user/$uid" "/run/user/$uid/systemd/private" "/run/user/$uid/bus"
"${as_user[@]}" systemctl --user show -p Version
"${as_user[@]}" systemd-run --user --quiet --wait --pipe --collect --working-directory="$home/src" \
    --setenv=LANG=C.UTF-8 -- "$home/src/tests/verify/inside.sh" "${1:-installed}" "$revision"

#!/usr/bin/env bash
set -euo pipefail
[[ $(id -un) == odverify && $HOME == /home/odverify && $(git rev-parse HEAD) == "$2" ]]
[[ $(cat /proc/self/cgroup) == *"/user@$UID.service/"* && ! -e $HOME/.local/share/agent-desktop ]]
id
cat /proc/self/cgroup
stat -c "%A %U %G %n" "/run/user/$UID" "/run/user/$UID/systemd/private" "/run/user/$UID/bus"
SYSTEMD_LOG_LEVEL=debug systemctl --user show -p Version
printf 'SHA %s on %s, %s CPUs\n' "$2" "$(uname -r)" "$(nproc)"
grep -m1 'model name' /proc/cpuinfo
grep -E 'MemTotal|SwapTotal' /proc/meminfo
dpkg-query -W python3 systemd
case $1 in
    fast)
        shellcheck -ax -P SCRIPTDIR -P lib bin/agent-desktop lib/session lib/chrome-launch install.sh mcp/*.sh tests/*.sh tests/verify/*.sh
        tests/run.sh
        python3 tests/verify/model.py --count 1000
        ;;
    installed)
        dpkg-query -W tigervnc-standalone-server xfce4-session xfwm4 google-chrome-stable libreoffice-calc
        google-chrome --version
        ./install.sh
        release=$(realpath -e "$HOME/.local/lib/owndesk/current")
        [[ ${release##*/} == "$(git rev-parse --short HEAD)" && -e $release/.complete ]]
        for file in bin/agent-desktop lib/session lib/apps.py mcp/{server,worker,accessibility}.py; do
            cmp "$file" "$release/$file"
        done
        systemctl --user is-active agent-desktop-reaper.timer
        echo 'Running tests/e2e.sh against installed release'
        python3 tests/verify/check.py tests/e2e.sh "$release"
        ;;
    *) exit 2 ;;
esac

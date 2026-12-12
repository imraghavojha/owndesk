#!/usr/bin/env bash
set -euo pipefail
[[ $(id -un) == odverify && $HOME == /home/odverify && $(git rev-parse HEAD) == "$2" ]]
[[ $(cat /proc/self/cgroup) == *"/user@$UID.service/"* && ! -e $HOME/.local/share/agent-desktop ]]
id
cat /proc/self/cgroup
stat -c "%A %U %G %n" "/run/user/$UID" "/run/user/$UID/systemd/private" "/run/user/$UID/bus"
systemctl --user show -p Version
printf 'SHA %s on %s, %s CPUs\n' "$2" "$(uname -r)" "$(nproc)"
grep -m1 'model name' /proc/cpuinfo
grep -E 'MemTotal|SwapTotal' /proc/meminfo
dpkg-query -W python3 systemd
case $1 in
    fast)
        shellcheck -ax -P SCRIPTDIR -P lib bin/agent-desktop lib/session lib/chrome-launch install.sh mcp/*.sh tests/*.sh tests/verify/*.sh
        tests/run.sh
        ;;
    installed|isolation|profiles|gui)
        dpkg-query -W tigervnc-standalone-server xfce4-session xfwm4 google-chrome-stable libreoffice-calc
        google-chrome --version
        ./install.sh
        release=$(realpath -e "$HOME/.local/lib/owndesk/current")
        [[ ${release##*/} == "$(git rev-parse --short HEAD)" && -e $release/.complete ]]
        for file in bin/agent-desktop lib/session lib/apps.py mcp/{server,worker,accessibility}.py; do
            cmp "$file" "$release/$file"
        done
        systemctl --user is-active agent-desktop-reaper.timer
        summary() {
            systemctl --user list-units --no-legend --plain 'agent-desktop@*.service' 'agent-desktop-handoff@*.service' |
                awk '{print "unit", $2, $3, $4}' | sort | uniq -c
            systemctl --user show -p Result -p ExecMainStatus -p ExecMainCode 'agent-desktop@*.service' |
                sort | uniq -c
            journalctl --user --since=-20min --no-pager -o cat |
                grep -oE 'Failed with result .[a-z-]+.|Failed to start Persistent agent|Killing remaining desktop process [0-9]+ \([a-z0-9.-]+\)|Remaining desktop processes|Leaving ambiguous desktop process|Control process exited|Permission denied|No such file|not found|[A-Za-z]+Error:|line [0-9]+|Errno [0-9]+|Exception|failed to open|Failed to connect|failed to start|aborting|core dump|status=[0-9]+/[A-Z]+|timed out|Service hold-off|Core dumped|Out of memory' |
                sort | uniq -c || :
        }
        trap summary ERR
        if [[ $1 == installed ]]; then
            echo 'Running tests/e2e.sh against installed release'
            python3 tests/verify/check.py tests/e2e.sh "$release"
        else
            python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B "tests/verify/$1.py" "$release"
        fi
        ;;
    *) exit 2 ;;
esac

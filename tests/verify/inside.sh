#!/usr/bin/env bash
set -Eeuo pipefail
[[ $(id -un) == odverify && $HOME == /home/odverify && $(git rev-parse HEAD) == "$2" ]]
[[ $XDG_CONFIG_HOME == "$HOME/.config" && $XDG_CACHE_HOME == "$HOME/.cache" ]]
[[ $XDG_DATA_HOME == "$HOME/.local/share" && $XDG_STATE_HOME == "$HOME/.local/state" ]]
[[ $(cat /proc/self/cgroup) == *"/user@$UID.service/"* && ! -e $HOME/.local/share/agent-desktop ]]
if [[ $3 != suite ]]; then export VERIFY_TASK=$3; fi
export VERIFY_SEED=$4
first=$5
control=$6
base=$(cd tests/verify && python3 -BS -c 'from report import ORIGINAL, HISTORICAL
import sys
print({"main": HISTORICAL, "optimized": ORIGINAL}[sys.argv[1]])' "$control")
echo "Control $base"
id
cat /proc/self/cgroup
stat -c "%A %U %G %n" "/run/user/$UID" "/run/user/$UID/systemd/private" "/run/user/$UID/bus"
systemctl --user show -p Version
printf 'SHA %s on %s, %s CPUs\n' "$2" "$(uname -r)" "$(nproc)"
grep -m1 'model name' /proc/cpuinfo
grep -E 'MemTotal|SwapTotal' /proc/meminfo
dpkg-query -W python3 systemd
case $1 in
    baseline|pair|compare|profile|study|web|pressure|reclaim|budget|endurance|first|first-pressure|agents|isolation|gui|tasks|soak|transfers)
        slice=/sys/fs/cgroup/user.slice/user-$UID.slice
        read -r quota period < "$slice/cpu.max"
        if [[ $quota == max ]] || (( quota != 2 * period )); then
            echo 'Missing two-core quota'
            exit 1
        fi
        python3 -IS -c 'import os, sys; sys.exit(len(os.sched_getaffinity(0)) != 2)'
        cat "$slice/"{cpu.max,cpuset.cpus.effective}
        ;;
esac
select_release() {
    local source=$1 file timer
    # Enabling a timer records the resolved path of that release in timers.target.wants.
    if systemctl --user is-active --quiet agent-desktop-reaper.timer; then
        systemctl --user disable --now agent-desktop-reaper.timer
    fi
    (cd "$source" && ./install.sh)
    release=$(realpath -e "$HOME/.local/lib/owndesk/current")
    [[ ${release##*/} == "$(git -C "$source" rev-parse --short HEAD)" && -e $release/.complete ]]
    git -C "$source" diff --quiet HEAD -- AGENTS.md bin lib config mcp systemd
    git -C "$source" ls-files -z -- AGENTS.md bin lib config mcp systemd |
    while IFS= read -r -d '' file; do
        if [[ $file == systemd/*.service ]]; then
            # The installer resolves the home specifier in these command paths.
            sed "s|%h/.local/lib/owndesk/current|$HOME/.local/lib/owndesk/current|g" "$source/$file" |
                cmp - "$release/$file"
        else
            cmp "$source/$file" "$release/$file"
        fi
    done
    systemctl --user is-active agent-desktop-reaper.timer
    timer=$(systemctl --user show -p FragmentPath --value agent-desktop-reaper.timer)
    [[ $timer -ef $release/systemd/agent-desktop-reaper.timer ]]
}

measure() {
    local plan=$1 src label round failed=0
    git worktree add --detach "$HOME/original" "$base"
    local order=(A B A B)
    if [[ $first == candidate ]]; then order=(B A B A); fi
    if [[ $plan == profile || $plan == endurance ]]; then order=("${order[@]:0:2}"); fi
    if [[ $plan == agents ]]; then order=(A B B A); fi
    if [[ $plan == baseline ]]; then order=(A); fi
    for round in "${!order[@]}"; do
        label=${order[round]}
        src=$PWD
        if [[ $label == A ]]; then src=$HOME/original; fi
        select_release "$src"
        if [[ $plan == tasks ]]; then
            # Use a fresh desktop per task and the same seed in adjacent A/B rounds.
            printf 'Graded tasks %s, round %d, release %s\n' "$label" "$round" "${release##*/}"
            VERIFY_SEED=$((10#$VERIFY_SEED + round / 2)) \
                python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B tests/verify/gui.py "$release" || failed=1
            mv "$HOME/results/gui.json" "$HOME/results/gui-$round.json"
            continue
        fi
        if [[ $plan == agents ]]; then
            python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B tests/verify/agent_eval.py \
                "$release" "$(git -C "$src" rev-parse HEAD)" "$label" "$((round / 2))"
            continue
        fi
        if [[ $plan == profile ]]; then
            python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B tests/verify/profile_costs.py "$release"
            continue
        fi
        if [[ $plan == first || $plan == first-pressure ]]; then
            python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B tests/verify/first_input.py \
                "$release" "$(git -C "$src" rev-parse HEAD)" "$label" "$round" "$plan" || failed=1
            continue
        fi
        local driver=bench
        case $plan in web|pressure|reclaim|budget|endurance) driver=browser ;; esac
        python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B "tests/verify/$driver.py" \
            "$release" "$(git -C "$src" rev-parse HEAD)" "$label" "$round" "$plan"
    done
    if [[ $plan == first || $plan == first-pressure ]]; then
        python3 -B tests/verify/first_report.py --control "$base" "$HOME/results/first.jsonl" > "$HOME/results/first.csv" || failed=1
    fi
    (( failed == 0 )) || return 1
    if [[ $plan == compare || $plan == pair ]]; then
        python3 -B tests/verify/report.py --control "$base" "$HOME/results/metrics.jsonl" --metric whole_mib --metric cold_ms
    elif [[ $plan == web || $plan == pressure || $plan == reclaim || $plan == budget || $plan == endurance ]]; then
        python3 -B tests/verify/browser_report.py --control "$base" "$HOME/results/browser.jsonl" > "$HOME/results/browser.csv"
    elif [[ $plan == study ]]; then
        local args=()
        if [[ $control == main ]]; then args+=(--historical); fi
        python3 -B tests/verify/study.py "$HOME/results/metrics.jsonl" "${args[@]}"
    elif [[ $plan == agents ]]; then
        "$release/mcp/.venv/bin/python" -B tests/verify/agent_eval.py --report "$HOME/results/agents.jsonl"
    fi
}

case $1 in
    fast)
        shellcheck -ax -P SCRIPTDIR -P lib bin/agent-desktop lib/session lib/chrome-launch install.sh mcp/*.sh tests/*.sh tests/verify/*.sh
        tests/run.sh
        ;;
    installed|isolation|profiles|gui|tasks|faults|soak|transfers|extended|baseline|pair|compare|profile|study|web|pressure|reclaim|budget|endurance|first|first-pressure|agents)
        tests/client.sh
        dpkg-query -W tigervnc-standalone-server xfce4-session xfwm4 google-chrome-stable libreoffice-calc
        google-chrome --version
        summary() {
            trap - ERR
            systemctl --user list-units --no-legend --plain 'agent-desktop@*.service' 'agent-desktop-handoff@*.service' |
                awk '{print "unit", $2, $3, $4}' | sort | uniq -c
            systemctl --user show -p Result -p ExecMainStatus -p ExecMainCode 'agent-desktop@*.service' |
                sort | uniq -c
            journalctl --user --since=-20min --no-pager -o cat |
                grep -oE 'Failed with result .[a-z-]+.|Failed to start Persistent agent|Killing remaining desktop process [0-9]+|Remaining desktop processes|Leaving ambiguous desktop process|Control process exited|Permission denied|No such file|not found|line [0-9]+|Errno [0-9]+|Exception|failed to open|Failed to connect|failed to start|aborting|core dump|status=[0-9]+/[A-Z]+|timed out|Service hold-off|Core dumped|Out of memory|XFCE did not become ready|XFCE or the application launcher exited|Xtigervnc exited|did not become ready|Cannot open display|Could not connect' |
                sort | uniq -c || :
        }
        trap summary ERR
        case $1 in
            baseline|pair|compare|profile|study|web|pressure|reclaim|budget|endurance|first|first-pressure|agents|tasks) measure "$1"; exit ;;
        esac
        if [[ $1 == profiles || $1 == extended ]]; then
            # Upgrade in place from a stopped, authenticated synthetic profile.
            git worktree add --detach "$HOME/original" "$base"
            select_release "$HOME/original"
            python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B tests/verify/profiles.py "$release" prepare "$base"
        fi
        select_release "$PWD"
        run_check() {
            python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B "tests/verify/$1.py" "$release"
        }
        if [[ $1 == extended ]]; then
            python3 tests/verify/model.py --count 100000
            python3 tests/verify/model.py --cli --count 200 --mutations
            tests/e2e.sh "$release"
            run_check isolation
            run_check soak
            VERIFY_REPEATS=4 run_check gui
            run_check profiles
        elif [[ $1 == profiles ]]; then
            run_check profiles
            # Roll back with the same installer and a closed, synthetic profile.
            select_release "$HOME/original"
            python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B tests/verify/profiles.py "$release" rollback
            select_release "$PWD"
            ./install.sh --uninstall
            current=$HOME/.local/lib/owndesk/current
            [[ ! -e $current && ! -L $current ]]
            for unit in systemd/*; do [[ ! -L $HOME/.config/systemd/user/${unit##*/} ]]; done
            if systemctl --user is-active --quiet agent-desktop-reaper.timer; then exit 1; fi
            select_release "$PWD"
            python3 tests/verify/check.py "$release/mcp/.venv/bin/python" -B tests/verify/profiles.py "$release" reinstall
        elif [[ $1 == installed ]]; then
            echo 'Running tests/e2e.sh against installed release'
            tests/e2e.sh "$release"
        else
            run_check "$1"
        fi
        ;;
    *) exit 2 ;;
esac

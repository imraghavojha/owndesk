#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
venv=$PWD/d-pyautogui/.venv
[[ -x $venv/bin/python ]] || ./d-pyautogui/build-venv.sh
export LD_LIBRARY_PATH="$venv/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
for script in agent-desktop chrome-launch session *.sh d-pyautogui/*.sh tests/*.sh; do bash -n "$script"; done
./agent-desktop --help >/dev/null
for invalid in 'click 1280 1' 'key -h' 'start --wait xx' 'record pause' 'handoff --timeout 1' 'prune --days -1'; do
    if message=$(env -u T3CODE_THREAD_ID -u AGENT_DESKTOP_ID ./agent-desktop $invalid 2>&1); then
        echo "Accepted $invalid" >&2; exit 1
    fi
    [[ $message == *Usage:* || $message == *"error: --days"* ]] || { echo "$message" >&2; exit 1; }
done
if env -u T3CODE_THREAD_ID -u AGENT_DESKTOP_ID ./agent-desktop status 2>/dev/null; then exit 1; fi
xvfb-run -a -s '-screen 0 1280x800x24' "$venv/bin/python" -B tests/protocol.py

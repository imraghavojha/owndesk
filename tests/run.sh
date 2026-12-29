#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
tests/agent-check.sh
venv=$PWD/mcp/.venv
# Test the binary built from this checkout, including the embedded tool schema.
./mcp/build-venv.sh
tests/client.sh
python3 -IB tests/agent_python.py
for script in bin/agent-desktop lib/chrome-launch lib/session lib/sudo lib/*.sh install.sh mcp/*.sh tools/*.sh tests/*.sh tests/verify/*.sh; do bash -n "$script"; done
./bin/agent-desktop --help >/dev/null
for invalid in 'shot --full' 'open --wait' 'start --wait xx' 'record pause' 'handoff --timeout 1' 'prune --days -1'; do
    read -r -a args <<< "$invalid"
    if message=$(env -u T3CODE_THREAD_ID -u AGENT_DESKTOP_ID ./bin/agent-desktop "${args[@]}" 2>&1); then
        echo "Accepted $invalid" >&2; exit 1
    fi
    [[ $message == *Usage:* || $message == *"error: --days"* ]] || { echo "$message" >&2; exit 1; }
done
for removed in click dclick move drag type paste key scroll windows; do
    message=$(./bin/agent-desktop "$removed" 1 2>&1) && { echo "Accepted $removed" >&2; exit 1; }
    [[ $message == *"Unknown verb $removed"* ]] || { echo "$message" >&2; exit 1; }
done
if env -u T3CODE_THREAD_ID -u AGENT_DESKTOP_ID ./bin/agent-desktop status 2>/dev/null; then exit 1; fi
# The guide releases the login desktop by the ID the CLI reserves for it.
login_id=$(bash -c 'source lib/common.sh; echo "$login_desktop_id"')
grep -q "AGENT_DESKTOP_ID=$login_id agent-desktop release" README.md
tests/lifecycle.sh
python3 -IB -m unittest discover -s tests -p "test_*.py"
python3 -IB tests/display-clean.py
if command -v openbox >/dev/null; then tests/openbox.sh; fi
"$venv/bin/python" -B tests/wire.py
"$venv/bin/python" -B tests/verify/check_counters.py
"$venv/bin/python" -B tests/verify/check_grading.py
"$venv/bin/python" -B tests/verify/check_agent.py
python3 tests/verify/model.py --count 1000
python3 tests/verify/model.py --cli --count 3 --mutations
xvfb-run -a -s '-screen 0 1280x800x24' "$venv/bin/python" -B tests/protocol.py
runtime=$(mktemp -d)
trap 'rm -rf -- "$runtime"' EXIT
env -u NO_AT_BRIDGE -u AT_SPI_BUS_ADDRESS XDG_RUNTIME_DIR="$runtime" GIO_USE_VFS=local \
    xvfb-run -a dbus-run-session -- /usr/bin/python3 -IB tests/clipboard.py
env -u NO_AT_BRIDGE -u AT_SPI_BUS_ADDRESS XDG_RUNTIME_DIR="$runtime" GIO_USE_VFS=local \
    xvfb-run -a dbus-run-session -- /usr/bin/python3 -IB tests/busy-dialog.py

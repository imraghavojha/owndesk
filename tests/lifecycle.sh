#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
export fixture
mkdir "$fixture/bin" "$fixture/lib"
cp bin/agent-desktop "$fixture/bin/"
cp lib/{session,common.sh,handoff.sh} "$fixture/lib/"
# Redirect all three desktop roots and manager calls away from live services.
cat >> "$fixture/lib/common.sh" <<'STUB'
manager_runtime=$fixture
desktop_state=$fixture/state
desktop_data=$fixture/data
userctl() {
    case $1 in
        list-units) echo "agent-desktop@$token.service" ;;
        show) echo inactive ;;
        stop) echo "$2" >> "$fixture/stopped" ;;
        *) return 1 ;;
    esac
}
STUB

token=000000000001
export token AGENT_DESKTOP_IDLE_SECONDS=1
cli=$fixture/bin/agent-desktop
mkdir -p "$fixture/state/$token" "$fixture/agent-desktop-$token"
touch -d @1 "$fixture/agent-desktop-$token/lease"
exec 8>>"$fixture/state/$token/batch.lock"
flock -x 8
"$cli" _reap --only "$token"
[[ ! -e $fixture/stopped ]]
exec 8>&-
"$cli" _reap --only "$token"
[[ $(<"$fixture/stopped") == "agent-desktop@$token.service" ]]
echo 'PASS reaping skips a locked batch and stops an expired idle desktop'

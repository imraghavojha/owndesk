#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
export fixture
mkdir "$fixture/bin" "$fixture/lib" "$fixture/units"
cp bin/agent-desktop "$fixture/bin/"
cp lib/{session,common.sh,handoff.sh} "$fixture/lib/"
# Redirect all three desktop roots and manager calls away from live services.
cat >> "$fixture/lib/common.sh" <<'STUB'
manager_runtime=$fixture
desktop_state=$fixture/state
desktop_data=$fixture/data
userctl() {
    local file=$fixture/units/${!#} status=inactive
    if [[ -f $file ]]; then status=$(<"$file"); fi
    case $1 in
        list-units) (cd "$fixture/units" && printf '%s\n' agent-desktop@*.service) ;;
        list-jobs)
            if [[ $status == deactivating ]]; then echo "42 ${!#} stop running"; fi ;;
        is-active) [[ $status == active ]] ;;
        start)
            echo activating > "$file"
            if [[ $2 != --no-block ]]; then
                while [[ $(<"$file") == activating ]]; do sleep 0.1; done
            fi ;;
        show)
            if [[ $* == *'-p Job'* ]]; then
                echo "ActiveState=$status"
                if [[ $* == *'-p InvocationID'* ]]; then echo InvocationID=fixture; fi
                if [[ $status == activating || $status == deactivating ]]; then echo Job=42; else echo Job=; fi
            elif [[ $* == *'-p InvocationID'* ]]; then
                echo fixture
            else
                echo "$status"
            fi ;;
        stop)
            if [[ -e $fixture/slow-stop ]]; then
                echo deactivating > "$file"
                if [[ $2 != --no-block ]]; then
                    while [[ -e $file ]]; do sleep 0.1; done
                fi
            else
                rm "$file"
            fi ;;
        *) return 1 ;;
    esac
}
STUB

healthy=$(printf healthy | sha256sum)
healthy=${healthy:0:12}
cold=$(printf cold | sha256sum)
cold=${cold:0:12}
for token in "$healthy" "$cold"; do
    mkdir -p "$fixture/state/$token" "$fixture/agent-desktop-$token"
    printf ':20\nunix:path=/unused\n' > "$fixture/agent-desktop-$token/display"
    echo fixture > "$fixture/agent-desktop-$token/Xauthority"
done
cli=$fixture/bin/agent-desktop
lease=$fixture/agent-desktop-$healthy/lease
unit=$fixture/units/agent-desktop@$healthy.service
echo healthy > "$fixture/state/$healthy/thread-id"
echo active > "$unit"
export AGENT_DESKTOP_IDLE_SECONDS=1
touch -d @1 "$lease"
exec 8>>"$fixture/state/$healthy/batch.lock"
flock -x 8
"$cli" _reap --only "$healthy"
[[ -f $unit ]]
exec 8>&-
generation=123456789abcdef0123456789abcdef0
echo "$generation" > "$fixture/agent-desktop-$healthy/last-handoff"
AGENT_DESKTOP_ID=healthy "$cli" handoff-active
AGENT_DESKTOP_ID=healthy "$cli" release
[[ $(<"$fixture/state/$healthy/handoff-releases/$generation") == "$(stat -c '%d:%i' -- "$lease")" ]]
AGENT_DESKTOP_IDLE_SECONDS=60 "$cli" _reap --only "$healthy"
[[ -f $unit ]]
echo 'PASS release after listener failure renews the lease before reaping'

touch -d @1 "$lease"
"$cli" _reap --only "$healthy"
[[ ! -e $unit ]]
echo 'PASS reaping skips a locked batch and stops an expired idle desktop'

export AGENT_DESKTOP_MAX=2 AGENT_DESKTOP_EXPECTED_DISPLAY=:20
AGENT_DESKTOP_EXPECTED_LEASE=$(stat -c '%d:%i' -- "$lease")
export AGENT_DESKTOP_EXPECTED_LEASE
echo active > "$unit"
cold_unit=$fixture/units/agent-desktop@$cold.service
AGENT_DESKTOP_ID=cold timeout 15 "$cli" start > "$fixture/start.log" &
starter=$!
trap 'echo active > "$cold_unit"; wait "$starter" || true; rm -rf -- "$fixture"' EXIT
for ((i=0; i<100; i++)); do
    [[ -s $cold_unit ]] && break
    sleep 0.05
done
[[ $(<"$cold_unit") == activating ]]
AGENT_DESKTOP_ID=healthy "$cli" _guard
status=0
AGENT_DESKTOP_ID=third "$cli" start --wait 0 || status=$?
[[ $status == 124 ]]
echo active > "$cold_unit"
wait "$starter"
trap 'rm -rf -- "$fixture"' EXIT
[[ $(<"$fixture/start.log") == DISPLAY=:20* ]]
echo 'PASS an activating desktop reserves its slot while another worker runs'

touch "$fixture/slow-stop"
for args in stop "_reap --only $cold"; do
    echo active > "$cold_unit"
    touch -d @1 "$fixture/agent-desktop-$cold/lease"
    read -r -a command <<< "$args"
    AGENT_DESKTOP_ID=cold timeout 15 "$cli" "${command[@]}" > "$fixture/stop.log" &
    stopper=$!
    trap 'rm -f -- "$cold_unit"; wait "$stopper" || true; rm -rf -- "$fixture"' EXIT
    for ((i=0; i<100; i++)); do
        [[ $(<"$cold_unit") == deactivating ]] && break
        sleep 0.05
    done
    [[ $(<"$cold_unit") == deactivating ]]
    AGENT_DESKTOP_ID=healthy "$cli" _guard
    for id in third cold; do
        status=0
        AGENT_DESKTOP_ID=$id "$cli" start --wait 0 || status=$?
        [[ $status == 124 ]]
    done
    kill -0 "$stopper"
    rm "$cold_unit"
    wait "$stopper"
    trap 'rm -rf -- "$fixture"' EXIT
done
echo 'PASS manual and idle stops reserve their slots while another worker runs'

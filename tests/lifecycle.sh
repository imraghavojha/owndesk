#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
export fixture
mkdir "$fixture/bin" "$fixture/lib" "$fixture/units"
cp bin/agent-desktop "$fixture/bin/"
cp lib/{session,common.sh,handoff.sh,chrome-seed.py,prune.py,pool.py,wait-slot.py} "$fixture/lib/"
# Redirect all three desktop roots and manager calls away from live services.
cat >> "$fixture/lib/common.sh" <<'STUB'
manager_runtime=$fixture
desktop_state=$fixture/state
desktop_data=$fixture/data
userctl() {
    local file=$fixture/units/${!#} status=inactive
    if [[ -f $file ]]; then status=$(<"$file"); fi
    case $1 in
        list-units)
            for file in "$fixture/units"/agent-desktop@*.service; do
                if [[ -f $file && $(<"$file") != inactive ]]; then basename "$file"; fi
            done ;;
        list-jobs)
            case ${reap_probe:-} in
                # Match an arriving MCP call's nonblocking batch lock.
                batch) flock -xn "$state/batch.lock" true || touch "$fixture/input-blocked" ;;
                renew) touch "$runtime/lease" ;;
            esac
            if [[ $status == deactivating || -e $file.stop ]]; then echo "42 ${!#} stop running"; fi
            if [[ ${!#} == 'agent-desktop@*.service' ]]; then
                for file in "$fixture/units"/agent-desktop@*.service; do
                    if [[ -f $file && $(<"$file") == deactivating ]]; then echo "42 ${file##*/} stop running"; fi
                done
            fi
            if [[ -e $fixture/queued && ${!#} == 'agent-desktop@*.service' ]]; then
                echo "43 agent-desktop@$(<"$fixture/queued").service start waiting"
            fi ;;
        is-active) [[ $status == active ]] ;;
        start)
            if [[ -e $fixture/queued ]]; then echo inactive > "$file"; else echo activating > "$file"; fi
            if [[ $2 != --no-block ]]; then
                while [[ $(<"$file") == activating ]]; do sleep 0.1; done
            fi ;;
        show)
            if [[ -e $fixture/empty-unit && ${!#} == agent-desktop@*.service ]]; then return 0; fi
            if [[ $* == *'-p Id '* ]]; then
                printf 'Id=%s\n' "$unit"
                userctl show -p ActiveState -p Job "$unit"
                [[ ! -e $fixture/no-listener ]] || return 0
                printf '\nId=%s\n' "$handoff_unit"
                userctl show -p ActiveState -p Job "$handoff_unit"
            elif [[ $* == *'-p Job'* ]]; then
                echo "ActiveState=$status"
                if [[ $* == *'-p InvocationID'* ]]; then echo InvocationID=fixture; fi
                if [[ $status == activating || $status == deactivating || -e $file.stop || -e $fixture/queued ]]; then echo Job=42; else echo Job=; fi
            elif [[ $* == *'-p InvocationID'* ]]; then
                echo fixture
            else
                echo "$status"
            fi ;;
        stop)
            if [[ -e $fixture/fail-stop ]]; then
                echo failed > "$file"
            elif [[ -e $fixture/slow-stop ]]; then
                echo deactivating > "$file"
                if [[ $2 != --no-block ]]; then
                    while [[ -e $file ]]; do sleep 0.1; done
                fi
            else
                rm "$file"
            fi ;;
        link)
            shift 2
            for file in "$@"; do ln -sfT -- "$file" "$XDG_CONFIG_HOME/systemd/user/${file##*/}"; done ;;
        enable|disable)
            [[ $2 == --now && $3 == agent-desktop-reaper.timer ]]
            echo "$1" > "$fixture/timer" ;;
        daemon-reload) : ;;
        *) return 1 ;;
    esac
}
STUB

# Use a separate shell so none of these XDG settings escape into the installer tests.
bash -euo pipefail <<'BUS_FIXTURE'
    export XDG_RUNTIME_DIR=$fixture/roots/run XDG_DATA_HOME=$fixture/roots/home XDG_DATA_DIRS=$fixture/roots/share
    runtime=$fixture/activation
    mkdir -p "$runtime" "$fixture/roots/"{run,home,share}/dbus-1/services
    printf '[D-BUS Service]\nName=org.example.Files\n' > "$XDG_DATA_HOME/dbus-1/services/files.service"
    printf '[D-BUS Service]\nName=org.example.Other\n' > "$XDG_DATA_DIRS/dbus-1/services/files.service"
    printf '[D-BUS Service]\nName=org.example.Reader\n' > "$XDG_RUNTIME_DIR/dbus-1/services/reader.service"
    for alias in org.freedesktop.secrets org.gnome.keyring org.gnome.keyring.SystemPrompter org.freedesktop.impl.portal.Secret; do
        printf '[D-BUS Service]\n Name = %s \t\n' "$alias" > "$XDG_DATA_HOME/dbus-1/services/$alias.service"
    done
    printf 'Name=org.freedesktop.secrets\r\n' > "$XDG_DATA_HOME/dbus-1/services/alias.service"
    export XDG_CONFIG_HOME=$fixture/roots/config
    python3 -IBS lib/session-setup.py "$runtime"
    [[ $runtime/dbus-services/files.service -ef $XDG_DATA_HOME/dbus-1/services/files.service ]]
    [[ $runtime/dbus-services/reader.service -ef $XDG_RUNTIME_DIR/dbus-1/services/reader.service ]]
    for file in "$XDG_DATA_HOME"/dbus-1/services/*.service; do
        if [[ ${file##*/} != files.service ]]; then
            [[ ! -L $runtime/dbus-services/${file##*/} ]] || { echo 'Unexpected activatable alias'; exit 1; }
        fi
    done
BUS_FIXTURE
echo 'PASS private bus file priority and denied service aliases'

python3 -IBS - "$fixture" <<'WM_FIXTURE'
from pathlib import Path
from runpy import run_path
import sys
import xml.etree.ElementTree as ET

helper = run_path("lib/xfce-seed.py")
seed, shortcuts = helper["seed"], helper["shortcuts"]
target = Path(sys.argv[1]) / "xfwm4.xml"
defaults = target.with_name("defaults")
defaults.write_text("theme=Private & Blue\nframe_opacity=95\nshow_dock_shadow=true\n"
                    "title_shadow_active=false\nplacement_ratio=20\nshadow_delta_y=-3\n"
                    "use_compositing=true\nworkspace_count=4\nextra=ignored\n")
template = Path("config/xfce/xfwm4.xml")
seed(template, target, defaults, ["config/session-config"])
assert {p.get("name"): (p.get("type"), p.get("value")) for p in ET.parse(target).findall("property/property")} == {
    "theme": ("string", "Private & Blue"), "frame_opacity": ("int", "95"), "show_dock_shadow": ("bool", "true"),
    "title_shadow_active": ("string", "false"), "shadow_delta_y": ("int", "-3"),
    "use_compositing": ("bool", "false"), "workspace_count": ("int", "1"),
}
target.write_text("existing preferences")
try:
    seed(template, target, defaults)
except FileExistsError:
    pass
assert target.read_text() == "existing preferences"
source = target.parent / "xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml"
source.parent.mkdir(parents=True)
source.write_text('<channel><property name="general"><property name="theme" type="string" value="local"/>'
                  '</property></channel>')
copy = target.with_name("new.xml")
seed(template, copy, defaults, ["config/session-config", target.parent])
names = {p.get("name") for p in ET.parse(copy).findall("property/property")}
assert "theme" not in names and "frame_opacity" in names
bindings = target.with_name("xfce4-keyboard-shortcuts.xml")
packaged = source.with_name(bindings.name)
layout = '<channel name="xfce4-keyboard-shortcuts">' + ''.join(
    f'<property name="{group}"><property name="default"><property name="F5" value="test">'
    '<property name="startup-notify" type="bool" value="true"/></property></property></property>'
    for group in ("commands", "xfwm4")) + "</channel>"
for customized in (layout.replace("default", "custom"), layout.replace("<channel ", '<channel locked="*" ')):
    packaged.write_text(customized)
    shortcuts(bindings, [target.parent])
    assert not bindings.exists()
packaged.write_text(layout)
shortcuts(bindings, [target.parent])
root = ET.parse(bindings)
assert len(root.findall(".//property[@name='override']")) == len(root.findall(".//property[@name='custom']")) == 2
assert len(root.findall(".//property[@name='startup-notify']")) == 2
bindings.write_text("mine")
shortcuts(bindings, [target.parent])
assert bindings.read_text() == "mine" and packaged.read_text() == layout
WM_FIXTURE
echo 'PASS only selected installed window settings are seeded into a new profile'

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
touch "$lease"
touch "$fixture/fail-stop"
status=0
failure=$(AGENT_DESKTOP_ID=healthy "$cli" stop 2>&1) || status=$?
[[ $status == 1 && $failure == *'cleanup failed'* && $failure != *'Stopped '* ]]
rm "$fixture/fail-stop"
echo active > "$unit"
echo 'PASS a failed stop is reported to the caller'
# The live desktop, not an attaching shell, chooses the desktop environment.
settings=$(OWNDESK_SESSION=openbox AGENT_DESKTOP_ID=healthy "$cli" env)
[[ $settings == *'XDG_CURRENT_DESKTOP=XFCE '* && $settings == *'DESKTOP_SESSION=xfce '* ]]
touch "$fixture/agent-desktop-$healthy/openbox"
settings=$(OWNDESK_SESSION=xfce AGENT_DESKTOP_ID=healthy "$cli" env)
[[ $settings == *'XDG_CURRENT_DESKTOP=Openbox '* && $settings == *'DESKTOP_SESSION=openbox '* ]]
rm "$fixture/agent-desktop-$healthy/openbox"
echo 'PASS attached shells use the window manager of the live desktop'
export AGENT_DESKTOP_IDLE_SECONDS=1
touch -d @1 "$lease"
exec 8>>"$fixture/state/$healthy/batch.lock"
flock -x 8
"$cli" _reap --only "$healthy"
[[ -f $unit ]]
exec 8>&-
generation=123456789abcdef0123456789abcdef0
echo "$generation" > "$fixture/agent-desktop-$healthy/last-handoff"
# A waiter reports a lost viewer (2) and a timeout (124), and agent input stays paused until release.
status=0
AGENT_DESKTOP_ID=healthy "$cli" wait-release --timeout 5 || status=$?
[[ $status == 2 ]]
echo active > "$fixture/units/agent-desktop-handoff@$healthy.service"
status=0
AGENT_DESKTOP_ID=healthy "$cli" wait-release --timeout 1 || status=$?
[[ $status == 124 ]]
rm "$fixture/units/agent-desktop-handoff@$healthy.service"
status=0
AGENT_DESKTOP_EXPECTED_LEASE=$(stat -c '%d:%i' -- "$lease") AGENT_DESKTOP_EXPECTED_DISPLAY=:20 \
    AGENT_DESKTOP_ID=healthy "$cli" _guard 2>/dev/null || status=$?
[[ $status == 3 ]]
echo 'PASS a handoff waiter reports a lost viewer and a timeout while input stays paused'
AGENT_DESKTOP_ID=healthy "$cli" handoff-active
AGENT_DESKTOP_ID=healthy "$cli" release
[[ $(<"$fixture/state/$healthy/handoff-releases/$generation") == "$(stat -c '%d:%i' -- "$lease")" ]]
reap_probe=batch AGENT_DESKTOP_IDLE_SECONDS=60 "$cli" _reap --only "$healthy"
[[ -f $unit ]]
[[ ! -e $fixture/input-blocked ]] || { echo 'Fresh lease blocked an MCP call'; exit 1; }
echo 'PASS release after listener failure renews the lease and leaves input available'

# The initial observation can go stale. A renewal before the stop decision wins.
touch -d @1 "$lease"
reap_probe=renew AGENT_DESKTOP_IDLE_SECONDS=60 "$cli" _reap --only "$healthy"
[[ -f $unit && $(stat -c %Y "$lease") -gt 1 ]]
echo 'PASS reaping rechecks a renewal under the lock'

touch -d @1 "$lease"
"$cli" _reap --only "$healthy"
[[ ! -e $unit ]]
echo 'PASS reaping skips a locked batch and stops an expired idle desktop'

export AGENT_DESKTOP_MAX=2 AGENT_DESKTOP_EXPECTED_DISPLAY=:20
AGENT_DESKTOP_EXPECTED_LEASE=$(stat -c '%d:%i' -- "$lease")
export AGENT_DESKTOP_EXPECTED_LEASE
echo active > "$unit"
cold_unit=$fixture/units/agent-desktop@$cold.service
# A listener can start before publishing a new generation. A release of the
# previous generation must never override an active or unreadable listener.
listener=$fixture/units/agent-desktop-handoff@$healthy.service
for phase in active activating deactivating reloading ""; do
    echo "$phase" > "$listener"
    status=0
    AGENT_DESKTOP_ID=healthy "$cli" _guard 2>/dev/null || status=$?
    if [[ -n $phase ]]; then
        [[ $status == 3 ]]
    else
        [[ $status != 0 ]] || { echo 'Guard accepted an unknown takeover state'; exit 1; }
    fi
done
rm "$listener"
touch "$fixture/no-listener"
if AGENT_DESKTOP_ID=healthy "$cli" _guard 2>/dev/null; then exit 1; fi
rm "$fixture/no-listener"
# Another desktop is checking readiness after admission.
AGENT_DESKTOP_ID=healthy flock -s "$fixture/agent-desktops.lock" "$cli" _guard
echo 'PASS active and ambiguous takeover state blocks worker input after a release'
# A reconnect can reuse a mapped token, but it cannot join a different
# thread or choose a token for a new mapping.
AGENT_DESKTOP_ID=healthy "$cli" _env "$healthy" >/dev/null
AGENT_DESKTOP_ID=healthy "$cli" _env "$cold" >/dev/null
[[ ! -e $fixture/state/$cold/thread-id ]]
status=0
AGENT_DESKTOP_ID=cold "$cli" _env "$healthy" >/dev/null 2>&1 || status=$?
[[ $status == 1 ]]
echo 'PASS a reconnect checks the full thread ID before returning the environment'
# Even with the token, lease and display of a running desktop, a caller
# identifying a different thread must never pass its worker guard.
env -u AGENT_DESKTOP_ID AGENT_DESKTOP_TOKEN="$healthy" T3CODE_THREAD_ID=healthy "$cli" _guard
status=0
env -u AGENT_DESKTOP_ID AGENT_DESKTOP_TOKEN="$healthy" T3CODE_THREAD_ID=cold "$cli" _guard 2>/dev/null || status=$?
[[ $status == 4 ]]
echo 'PASS a token hint cannot override the thread ID under the guard'
# A stop job can already be queued while ActiveState is still active.
touch "$unit.stop"
status=0
AGENT_DESKTOP_ID=healthy "$cli" _guard 2>/dev/null || status=$?
[[ $status == 4 ]]
status=0
AGENT_DESKTOP_ID=healthy "$cli" start --wait 0 2>/dev/null || status=$?
[[ $status == 124 ]]
rm "$unit.stop"
touch "$fixture/empty-unit"
if AGENT_DESKTOP_ID=healthy "$cli" start 2>/dev/null; then exit 1; fi
rm "$fixture/empty-unit"
echo 'PASS slot selection rejects a pending stop and a missing manager reply'
echo "$cold" > "$fixture/queued"
AGENT_DESKTOP_ID=cold timeout 15 "$cli" start > "$fixture/start.log" &
starter=$!
trap 'echo active > "$cold_unit"; wait "$starter" || true; rm -rf -- "$fixture"' EXIT
for ((i=0; i<100; i++)); do
    [[ -s $cold_unit ]] && break
    sleep 0.05
done
[[ $(<"$cold_unit") == inactive ]]
AGENT_DESKTOP_ID=healthy "$cli" _guard
# A worker bound to an earlier desktop is told to reattach.
for changed in AGENT_DESKTOP_EXPECTED_LEASE=0:0 AGENT_DESKTOP_EXPECTED_DISPLAY=:99; do
    status=0
    env "$changed" AGENT_DESKTOP_ID=healthy "$cli" _guard 2>/dev/null || status=$?
    [[ $status == 4 ]]
done
status=0
AGENT_DESKTOP_ID=third "$cli" start --wait 0 || status=$?
[[ $status == 124 ]]
echo activating > "$fixture/next-state"
mv "$fixture/next-state" "$cold_unit"
rm "$fixture/queued"
AGENT_DESKTOP_ID=healthy "$cli" _guard
status=0
AGENT_DESKTOP_ID=third "$cli" start --wait 0 || status=$?
[[ $status == 124 ]]
# The display file exists throughout this fixture. Only manager readiness
# allows the waiting start to return.
[[ ! -s $fixture/start.log ]]
kill -0 "$starter"
echo active > "$fixture/next-state"
mv "$fixture/next-state" "$cold_unit"
wait "$starter"
trap 'rm -rf -- "$fixture"' EXIT
[[ $(<"$fixture/start.log") == DISPLAY=:20* ]]
echo 'PASS a queued or activating desktop reserves its slot while another worker runs'

cat > "$fixture/lib/apps.py" <<'PYREC'
from pathlib import Path
import os
import sys
import time

assert sys.argv[-1] == "record-stop"
directory = Path(os.environ["fixture"])
(directory / "finalizing").touch()
while not (directory / "finalized").exists():
    time.sleep(.05)
PYREC
AGENT_DESKTOP_ID=cold timeout 12 "$cli" record stop &
recorder=$!
trap 'touch "$fixture/finalized"; wait "$recorder" || true; rm -rf -- "$fixture"' EXIT
for ((i=0; i<100; i++)); do
    [[ -e $fixture/finalizing ]] && break
    sleep 0.05
done
[[ -e $fixture/finalizing ]]
AGENT_DESKTOP_ID=healthy "$cli" _guard
kill -0 "$recorder"
touch "$fixture/finalized"
wait "$recorder"
trap 'rm -rf -- "$fixture"' EXIT
echo 'PASS a worker guards its desktop while another recorder is finalizing'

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
        AGENT_DESKTOP_ID=$id timeout 5 "$cli" start --wait 0 2> "$fixture/wait.err" || status=$?
        # The watchdog also exits 124, so check that the CLI gave up by itself.
        [[ $status == 124 && $(<"$fixture/wait.err") == *'Timed out waiting for a desktop slot.'* ]]
    done
    kill -0 "$stopper"
    rm "$cold_unit"
    wait "$stopper"
    trap 'rm -rf -- "$fixture"' EXIT
done
echo 'PASS manual and idle stops reserve their slots while another worker runs'

# Build two cheap releases with the same isolated manager and allocator as the CLI.
prefix=$fixture/prefix
# SSH config discovery also checks the default home for an existing installation.
# Never allow this fixture to resolve a live user's unit links.
export HOME=$fixture/home
mkdir -m 700 "$HOME"
export XDG_CONFIG_HOME=$fixture/config-home XDG_RUNTIME_DIR=$fixture
units=$XDG_CONFIG_HOME/systemd/user
mkdir -p "$units" "$fixture/mcp" "$fixture/manager"
cat > "$fixture/manager/systemctl" <<'CTL'
#!/usr/bin/env bash
set -eu
[[ $1 == --user ]]
shift
source "$fixture/lib/common.sh"
if [[ ${!#} == agent-desktop-reaper.timer ]]; then
    case $1 in
        is-active)
            if [[ -s $fixture/timer && $(<"$fixture/timer") == enable ]]; then echo active; exit 0; fi
            exit 3 ;;
        is-enabled)
            [[ -L $XDG_CONFIG_HOME/systemd/user/timers.target.wants/agent-desktop-reaper.timer ]]
            echo enabled; exit 0 ;;
        show)
            if [[ -e $fixture/fail-verify ]]; then rm "$fixture/fail-verify"; exit 1; fi
            echo "$XDG_CONFIG_HOME/systemd/user/agent-desktop-reaper.timer"; exit 0 ;;
        start)
            if [[ -e $fixture/replace-marker ]]; then
                rm "$fixture/replace-marker"
                cp "$fixture/prefix/current/.complete" "$fixture/other-marker"
                mv -f "$fixture/other-marker" "$fixture/prefix/current/.complete"
            fi
            echo enable > "$fixture/timer"; exit 0 ;;
        stop) echo disable > "$fixture/timer"; exit 0 ;;
    esac
fi
userctl "$@"
CTL
chmod +x "$fixture/manager/systemctl"
export PATH=$fixture/manager:$PATH
cp install.sh AGENTS.md "$fixture/"
cp lib/{collect,host,install,mcp_probe,register,releases}.py "$fixture/lib/"
# This host has a fixture user manager and a tiny build. Exercise preflight
# separately against real system dependencies on the disposable runner.
cat >> "$fixture/lib/host.py" <<'PREFLIGHT'

RUNTIME = Path(os.environ["fixture"])

def preflight(report, prefix, **kwargs):
    report.check("fixture.prerequisite", not (prefix.parent / "missing-dep").exists(), "missing")
PREFLIGHT
cp -r config systemd "$fixture/"
cat > "$fixture/mcp/build-venv.sh" <<'BUILD'
#!/usr/bin/env bash
set -eu
flock -nx "$fixture/agent-desktops.lock" true
cd -- "$(dirname -- "$0")"
if [[ -f $fixture/fail-build ]]; then exit 1; fi
mkdir -p .venv/bin
touch .venv/.runtime-ready
cat > .venv/bin/python <<'PYTHON'
#!/bin/bash
if [[ ${2:-} != -c ]]; then exec /usr/bin/python3 "$@"; fi
PYTHON
chmod +x .venv/bin/python
cat > server.py <<'SERVER'
import json
import sys
for request in map(json.loads, sys.stdin):
    if "id" in request:
        assert request["method"] in ("initialize", "tools/list")
        result = dict(capabilities=dict(tools={}), tools=[dict(name="python")])
        print(json.dumps(dict(id=request["id"], result=result)), flush=True)
SERVER
cp /usr/bin/true owndesk-mcp
if [[ -f $fixture/start-during-build ]]; then cp "$fixture/start-during-build" "$fixture/queued"; fi
BUILD
chmod +x "$fixture/mcp/build-venv.sh"
git init -q "$fixture"
git -C "$fixture" add AGENTS.md bin lib config mcp systemd
commit=(git -C "$fixture" -c user.name=Fixture -c user.email=fixture@example.org commit --no-gpg-sign -qm)
"${commit[@]}" first
installer=("$fixture/install.sh" --prefix "$prefix")
rm -- "$unit"
"${installer[@]}" --dry-run --client none >/dev/null
[[ ! -e $prefix && ! -e $fixture/timer ]]
touch "$fixture/missing-dep"
if "${installer[@]}" >/dev/null 2>&1; then exit 1; fi
[[ ! -e $prefix && ! -e $fixture/timer ]]
rm "$fixture/missing-dep"
first=$("${installer[@]}")
[[ $first -ef $prefix/current && $(<"$fixture/timer") == enable ]]
cmp "$fixture/config/dconf-profile" "$first/config/dconf-profile"
(
    export XDG_CONFIG_HOME="$fixture/chooser" DCONF_PROFILE="$first/config/chooser-profile"
    [[ $(dconf read /org/gtk/settings/file-chooser/window-size) == '(960, 600)' ]]
    [[ $(dconf read /org/gnome/desktop/interface/toolkit-accessibility) == true ]]
)
"${installer[@]}" --verify >/dev/null
[[ $("${installer[@]}") == "$first" && ! -L $prefix/rollback ]]
"${commit[@]}" second --allow-empty
touch "$fixture/fail-build"
if "${installer[@]}" >/dev/null 2>&1; then exit 1; fi
[[ $first -ef $prefix/current && ! -L $prefix/rollback ]]
rm "$fixture/fail-build"

refused() {
    local status=0 message
    message=$("${installer[@]}" "$@" 2>&1) || status=$?
    [[ $status == 1 && $message == *"Stop running desktops before "* && $first -ef $prefix/current ]]
}
for state in active activating queued; do
    if [[ $state == queued ]]; then echo "$cold" > "$fixture/queued"; else echo "$state" > "$cold_unit"; fi
    refused
    refused --uninstall
    rm -f -- "$cold_unit" "$fixture/queued"
done
echo "$cold" > "$fixture/start-during-build"
refused
rm -- "$fixture/start-during-build" "$fixture/queued"
touch "$fixture/fail-verify"
if "${installer[@]}" >/dev/null 2>&1; then exit 1; fi
[[ $first -ef $prefix/current && ! -L $prefix/rollback && $(<"$fixture/timer") == enable ]]
touch "$fixture/replace-marker"
if "${installer[@]}" >/dev/null 2>&1; then exit 1; fi
[[ ! -e $fixture/replace-marker && $first -ef $prefix/current && ! -L $prefix/rollback &&
    $(<"$fixture/timer") == enable ]]
second=$("${installer[@]}")
[[ $first != "$second" && $second -ef $prefix/current && $first -ef $prefix/rollback ]]
"${installer[@]}" --rollback --dry-run >/dev/null
[[ $second -ef $prefix/current ]]
"${installer[@]}" --rollback >/dev/null
[[ $first -ef $prefix/current && $second -ef $prefix/rollback ]]
"${installer[@]}" --verify >/dev/null
echo changed >> "$second/lib/common.sh"
if "${installer[@]}" --rollback >/dev/null 2>&1; then exit 1; fi
[[ $first -ef $prefix/current && $second -ef $prefix/rollback ]]
cp "$fixture/lib/common.sh" "$second/lib/common.sh"
"${installer[@]}" --rollback >/dev/null
[[ $second -ef $prefix/current ]]
echo 'PASS install plan, failed build, activation recovery, verified rollback and tamper refusal'
echo 'PASS the installer builds outside the pool lock and refuses a start queued before selection'

mkdir -p "$prefix/decaf" "$fixture/unrelated" "$fixture/data/$healthy"
touch "$fixture/data/$healthy/profile" "$fixture/state/$healthy/recording.mp4"
touch "$prefix/decaf/.complete" "$fixture/unrelated/keep"
ln -s -- "$fixture/unrelated" "$prefix/c0ffee"
"${installer[@]}" --uninstall
[[ $(<"$fixture/timer") == disable && ! -L $prefix/current && ! -e $first && ! -e $second ]]
for file in systemd/*; do [[ ! -L $units/${file##*/} ]]; done
[[ -f $prefix/decaf/.complete && -L $prefix/c0ffee && -f $fixture/unrelated/keep ]]
[[ -f $fixture/data/$healthy/profile && -f $fixture/state/$healthy/recording.mp4 ]]
echo 'PASS uninstall disables the timer and removes only its selector, releases and unit links'

# A full pool takes one slot from a desktop no agent session is using.
rm -f -- "$fixture"/units/* "$fixture/queued" "$fixture/slow-stop"
declare -A tokens=()
for id in one two new; do
    digest=$(printf '%s' "$id" | sha256sum)
    tokens[$id]=${digest:0:12}
    mkdir -p "$fixture/state/${tokens[$id]}" "$fixture/agent-desktop-${tokens[$id]}"
    echo "$id" > "$fixture/state/${tokens[$id]}/thread-id"
    printf ':21\nunix:path=/unused\n' > "$fixture/agent-desktop-${tokens[$id]}/display"
    echo fixture > "$fixture/agent-desktop-${tokens[$id]}/Xauthority"
done
holders=()
trap 'kill "${holders[@]}" 2>/dev/null || true; rm -rf -- "$fixture"' EXIT
pool() { # Each argument is ID=LEASE_EPOCH. A desktop of the new ID is never running.
    local entry
    rm -f -- "$fixture"/units/* "$fixture"/agent-desktop-*/lease "$fixture"/agent-desktop-*/last-handoff
    for entry in "$@"; do
        echo active > "$fixture/units/agent-desktop@${tokens[${entry%=*}]}.service"
        touch -d "@${entry#*=}" "$fixture/agent-desktop-${tokens[${entry%=*}]}/lease"
    done
}
connect() {
    local file=$fixture/state/${tokens[$1]}/client.lock
    (exec 7>>"$file"; flock -s 7; exec sleep 60) &
    holders+=("$!")
    until ! flock -xn "$file" true; do sleep 0.05; done
}
disconnect() { kill "${holders[@]}"; wait "${holders[@]}" 2>/dev/null || true; holders=(); }
running() { [[ -f $fixture/units/agent-desktop@${tokens[$1]}.service ]]; }
stopped() { [[ ! -f $fixture/units/agent-desktop@${tokens[$1]}.service ]]; }
start_new() {
    local file=$fixture/units/agent-desktop@${tokens[new]}.service starter i
    AGENT_DESKTOP_ID=new timeout 15 "$cli" start > "$fixture/evict.out" 2> "$fixture/evict.err" &
    starter=$!
    for ((i=0; i<300; i++)); do
        if [[ -f $file && $(<"$file") == activating ]]; then
            echo active > "$fixture/next-state"
            mv "$fixture/next-state" "$file"
            break
        fi
        kill -0 "$starter" 2>/dev/null || break
        sleep 0.05
    done
    wait "$starter"
}
busy() {
    local status=0
    start_new || status=$?
    [[ $status == 1 && $(<"$fixture/evict.err") == *'desktop slots are busy'* ]] && ! running new
}

pool one=1 two=1
connect two
start_new
[[ $(<"$fixture/evict.out") == 'DISPLAY=:21 size=1280x800' ]]
[[ $(<"$fixture/evict.err") == *"Stopping unused desktop one (${tokens[one]}) to free a slot."* ]]
stopped one
running two
disconnect
echo 'PASS a full pool stops an idle desktop without a connected session'

pool one=1 two=1
connect one
connect two
busy
running one
running two
status=0
"$cli" login 2> "$fixture/login.err" || status=$?
[[ $status == 1 && $(<"$fixture/login.err") == *'again when one is free.'* ]]
disconnect
echo 'PASS a full pool of connected desktops stays busy'
# They are idle and now disconnected. A real start could evict either one.
if AGENT_DESKTOP_ID=owndesk-smoke-0123456789abcdef0123456789abcdef "$cli" start 2>/dev/null; then exit 1; fi
running one
running two
echo 'PASS synthetic checks cannot evict an idle desktop'

# A queued start takes the slot when one of them leaves.
pool one=1 two=1
connect one
connect two
AGENT_DESKTOP_ID=new timeout 30 "$cli" start --wait 20 > "$fixture/queue.out" 2> "$fixture/queue.err" &
waiter=$!
until grep -q 'Waiting for a desktop slot' "$fixture/queue.err"; do kill -0 "$waiter"; sleep 0.1; done
python3 -IB - "$fixture" <<'WAITING'
import sys, time
from pathlib import Path
sys.path.insert(0, "lib")
from monitor import waiting
assert waiting(Path(sys.argv[1]), time.time())[0] == 1
WAITING
if grep -Eq "one|two" "$fixture/queue.err"; then echo "Leaked desktop name" >&2; exit 1; fi
rm "$fixture/units/agent-desktop@${tokens[one]}.service"
file=$fixture/units/agent-desktop@${tokens[new]}.service
until [[ -f $file && $(<"$file") == activating ]]; do kill -0 "$waiter"; sleep 0.1; done
echo active > "$fixture/next-state"
mv "$fixture/next-state" "$file"
wait "$waiter"
if compgen -G "$fixture/agent-desktop-wait.*" >/dev/null; then echo "Leaked queued caller" >&2; exit 1; fi
[[ $(<"$fixture/queue.out") == DISPLAY=:21* ]]
disconnect
echo 'PASS a queued start takes a slot when one frees'

# Stopping a desktop asks every app window to close, and leaves the panel and background alone.
mkdir "$fixture/fake"
cat > "$fixture/fake/wmctrl" <<'FAKE'
#!/bin/bash
[[ $1 == -i ]] && echo "$3" >> "$fixture/closed"
FAKE
cat > "$fixture/fake/xprop" <<'FAKE'
#!/bin/bash
if [[ $1 == -id ]]; then
    case $2 in
        0x00a00003) echo 'WM_CLASS = "xfce4-panel", "Xfce4-panel"' ;;
        0x01000007) echo 'WM_CLASS = "xfdesktop", "Xfdesktop"' ;;
        *) echo 'WM_CLASS = "libreoffice", "libreoffice-writer"' ;;
    esac
    exit
fi
printf '_NET_CLIENT_LIST(WINDOW): window id # 0x00a00003, 0x01000007'
polls=$(cat "$fixture/polls" 2>/dev/null || echo 0)
if [[ -e $fixture/closed ]]; then echo "$((polls + 1))" > "$fixture/polls"; fi
for id in 0x01800024 0x01c00003; do
    # A window outlives its close request by one look, as an app saving its state does.
    if ! grep -qx "$id" "$fixture/closed" 2>/dev/null || (( polls < 1 )); then
        printf ', %s' "$id"
    fi
done
FAKE
printf '#!/bin/bash\nexit 1\n' > "$fixture/fake/gdbus"
chmod +x "$fixture/fake/"*
PATH=$fixture/fake:$PATH "$fixture/lib/session" _service-stop "${tokens[one]}"
[[ $(<"$fixture/closed") == $'0x01800024\n0x01c00003' ]]
(( $(<"$fixture/polls") >= 2 ))  # It kept looking until the windows had gone.
echo 'PASS stopping a desktop asks its app windows to close'

pool one=1 two=1
connect two
echo 123456789abcdef0123456789abcdef0 > "$fixture/agent-desktop-${tokens[one]}/last-handoff"
busy
running one
disconnect
echo 'PASS a desktop with a pending handoff is never evicted'

# A desktop in the middle of a command keeps its slot. The default grace is one minute.
pool one="$(($(date +%s) - 65))" two=1
connect two
(exec 7>>"$fixture/state/${tokens[one]}/input.lock"; flock -x 7; until [[ -e $fixture/command-done ]]; do sleep 0.1; done) &
holder=$!
until ! flock -xn "$fixture/state/${tokens[one]}/input.lock" true; do sleep 0.05; done
busy
running one
touch "$fixture/command-done"
wait "$holder"
start_new
stopped one
disconnect
echo 'PASS eviction waits for a command in progress and for a minute of idleness'

pool one="$(($(date +%s) - 20))" two=1
connect two
busy
AGENT_DESKTOP_EVICT_SECONDS=08 start_new
stopped one
running two
disconnect
echo 'PASS a desktop with a recent lease is not evicted'

pool one=2000 two=1000
start_new
running one
stopped two
pool one=1000 two=2000
start_new
stopped one
running two
echo 'PASS eviction stops the desktop with the oldest lease'

rm -f -- "$fixture"/units/*

# The login desktop's Chrome profile seeds new profiles.
login=$(bash -c 'source "$1"; login_desktop_token' _ lib/common.sh)
[[ $login == "$(python3 -c 'import sys; sys.path.insert(0, "lib"); import prune; print(prune.LOGIN_TOKEN)')" ]]
source_profile=$fixture/data/$login/chrome
mkdir -p "$source_profile/Default/Network" "$source_profile/Default/Cache/Cache_Data" "$source_profile/GrShaderCache" \
    "$source_profile/optimization_guide_model_store/43" "$source_profile/Default/Extensions/WasmTtsEngine" \
    "$source_profile/Default/Code Cache/js" "$source_profile/GraphiteDawnCache" \
    "$source_profile/Default/DawnGraphiteCache" "$source_profile/Default/DawnWebGPUCache"
echo cookie > "$source_profile/Default/Network/Cookies"
echo state > "$source_profile/Local State"
ln -s fixture-host-1 "$source_profile/SingletonLock"
ln -s /etc/hostname "$source_profile/Default/linked"
touch "$source_profile/DevToolsActivePort" "$source_profile/BrowserMetrics-spare.pma" "$source_profile/Default/Cache/Cache_Data/x"
seed() { # TOKEN
    bash -c 'set -euo pipefail
        source "$fixture/lib/common.sh"
        source "$fixture/lib/session"
        select_desktop "$1"
        seed_chrome_profile "$(login_desktop_token)" || log "Could not copy sign-ins into $token. Chrome starts with an empty profile."' _ "$1"
}
seeded=${tokens[new]}
seed "$seeded"
target=$fixture/data/$seeded/chrome
[[ $(<"$target/Default/Network/Cookies") == cookie && -f "$target/Local State" ]]
[[ -d $target/Default/Extensions/WasmTtsEngine ]]
for name in SingletonLock DevToolsActivePort BrowserMetrics-spare.pma Default/Cache GrShaderCache Default/linked \
    optimization_guide_model_store GraphiteDawnCache Default/DawnGraphiteCache Default/DawnWebGPUCache \
    'Default/Code Cache'; do
    [[ ! -e $target/$name && ! -L $target/$name ]]
done
[[ -z $(find "$fixture/data/$seeded" -maxdepth 1 -name '.chrome.*') ]]
echo changed > "$source_profile/Default/Network/Cookies"
seed "$seeded"
[[ $(<"$target/Default/Network/Cookies") == cookie ]]
seed "$login"
[[ $(<"$source_profile/Default/Network/Cookies") == changed && ! -e $source_profile/chrome ]]
rm -rf -- "$target"
echo active > "$fixture/units/agent-desktop@$login.service"
[[ $(seed "$seeded" 2>&1) == *'while the login desktop is running'* && ! -e $target ]]
rm -- "$fixture/units/agent-desktop@$login.service"
mkfifo "$source_profile/Default/blocked"
[[ $(seed "$seeded" 2>&1) == *'Could not copy sign-ins'* && ! -e $target ]]
[[ -z $(find "$fixture/data/$seeded" -maxdepth 1 -name '.chrome.*') ]]
rm -- "$source_profile/Default/blocked"
# Aliasing the entire login directory must not turn an independent profile into the seed.
mv -- "$source_profile" "$source_profile.original"
ln -s -- "$source_profile.original" "$source_profile"
seed "$seeded"
linked=0
if [[ -e $target ]]; then
    echo 'Followed a linked login directory'
    mv -- "$target" "$fixture/unexpected-copy"
    linked=1
fi
unlink "$source_profile"
mv -- "$source_profile.original" "$source_profile"
# An inactive unit alone is insufficient when a Chrome owner is still alive.
ln -sfnT -- "$(hostname)-$$" "$source_profile/SingletonLock"
seed "$seeded" 2>/dev/null
[[ ! -e $target ]] || { echo 'Seeded a locked local profile'; exit 1; }
[[ $linked == 0 ]]
echo 'PASS new Chrome profiles copy the login profile without locks, caches or links'

# An alias at the destination can otherwise redirect startup writes into a sibling profile.
for relative in chrome chrome/Default chrome/Default/Preferences; do
    link=$fixture/data/$seeded/$relative
    mkdir -p -- "${link%/*}"
    ln -s "$fixture/data/$login/$relative" "$link"
    status=0
    error=$(AGENT_DESKTOP_ID=new "$cli" start 2>&1) || status=$?
    [[ $status == 1 && $error == *'Refusing a linked desktop'* && -L $link ]]
    unlink "$link"
done
echo 'PASS startup rejects linked profile destinations before service activation'

for invalid in 'login --timeout' 'login --timeout x' 'login -x' 'login a b' 'login --timeout 5 -x'; do
    read -r -a args <<< "$invalid"
    status=0
    message=$("$cli" "${args[@]}" 2>&1) || status=$?
    [[ $status == 1 && $message == *'Usage: agent-desktop login [--timeout SECONDS] [URL]'* ]]
done
"$cli" --help | grep -q '^  login \[--timeout SECONDS\] \[URL\]'
echo 'PASS login validates its arguments'

prune_root=$fixture/prune-data
mkdir -p "$prune_root/$login/chrome" "$prune_root/${tokens[one]}/chrome" "$fixture/prune-run"
find "$prune_root" -exec touch -h -d @1 {} +
python3 - "$fixture/lib" "$prune_root" "$fixture/prune-run" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from prune import prune
from unittest.mock import patch
with patch("pool.user_manager") as manager:
    manager.return_value.ListUnitsByPatterns.return_value = []
    prune(Path(sys.argv[2]), Path(sys.argv[3]), 7, False)
PY
[[ -d $prune_root/$login/chrome && ! -e $prune_root/${tokens[one]} ]]
echo 'PASS prune keeps the login profile however old'

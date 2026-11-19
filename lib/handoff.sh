#!/usr/bin/env bash

handoff_info() {
    python3 - "$state/handoff.json" "${1:-}" "${2:-}" <<'PYINFO'
import json, sys
from pathlib import Path

filename, desktop_id, view_only = sys.argv[1:]
handoff = json.loads(Path(filename).read_text())
url, reason = handoff["url"], handoff["reason"]
if desktop_id:
    print(f"{desktop_id}\t{url}\t{json.dumps(reason, ensure_ascii=False)}")
else:
    if view_only and not url.endswith(view_only):
        sys.exit("Release the interactive handoff before starting a view-only handoff.")
    print(url)
    print(f"Reason: {reason}", file=sys.stderr)
PYINFO
}

current_handoff_id() {
    cat -- "$runtime/last-handoff"
}

save_handoff() {
    python3 - "$state/handoff.json" "$1" "$2" "${3:-}" "$4" <<'PY'
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

filename, url, reason, recording_path, handoff_id = sys.argv[1:]
path = Path(filename)
handoff = {"id": handoff_id, "reason": reason, "url": url,
           "started_at": datetime.now(timezone.utc).isoformat()}
if recording_path:
    handoff["stopped_recording_path"] = recording_path
with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
    staged = Path(output.name)
    try:
        json.dump(handoff, output)
        output.write("\n")
        output.close()
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)
PY
}

allocate_handoff_port() {
    # The desktop allocation lock also serializes this history across desktops.
    # Never give a previously issued URL access to a new handoff.
    python3 - "$desktop_state/handoff-ports" <<'PY'
import errno
import os
import random
import socket
import sys

with open(sys.argv[1], "a+") as history:
    history.seek(0)
    used = {int(line) for line in history}
    candidates = list(set(range(10000, 65536)) - used)
    random.shuffle(candidates)
    for port in candidates:
        with socket.socket() as listener:
            try:
                listener.bind(("127.0.0.1", port))
            except OSError as exc:
                if exc.errno in (errno.EADDRINUSE, errno.EACCES):
                    continue
                raise
            history.write(f"{port}\n")
            history.flush()
            os.fsync(history.fileno())
            print(port)
            break
    else:
        sys.exit("ERROR No unused handoff port is available.")
PY
}

start_handoff() {
    local view_only=$1 reason=$2 port listeners pid attempt url websockify
    local recording_path id

    if ! handoff_active || [[ ! -f $state/handoff.json ]]; then
        websockify=$(command -v websockify) || die 'websockify is required.'
        [[ -r /usr/share/novnc/vnc.html ]] || die 'noVNC is required.'
        stop_handoff

        recording_path=$(python3 "$lib_dir/apps.py" request "$runtime" shutdown) ||
            die 'Could not verify that screen recording stopped. The handoff was not started.'
        if [[ -n $recording_path ]]; then log "Screen recording stopped: $recording_path"; fi

        port=$(allocate_handoff_port) || die 'Could not allocate a handoff port.'
        url="http://127.0.0.1:$port/vnc.html?autoconnect=1&resize=scale&reconnect=1$view_only"

        # Invalidate older observations even if the listener later disappears
        # without a release marker.
        read -r id < /proc/sys/kernel/random/uuid || die 'Could not generate a handoff ID.'
        id=${id//-/}
        printf '%s\n' "$id" > "$state/last-handoff" || die 'Could not record the change of control.'

        XDG_RUNTIME_DIR=$manager_runtime DBUS_SESSION_BUS_ADDRESS=unix:path=$manager_runtime/bus \
            systemd-run --user --quiet --collect --unit="$handoff_unit" --slice=agent-desktops.slice \
            --property=Type=exec --property="BindsTo=$unit" --property="After=$unit" \
            --property="ExecStopPost=/usr/bin/rm -f -- \"$state/handoff.json\"" \
            -- "$websockify" --web=/usr/share/novnc "127.0.0.1:$port" "127.0.0.1:$vnc_port" ||
            die "Could not start $handoff_unit. See journalctl --user -u $handoff_unit."

        pid=$(userctl show -p MainPID --value "$handoff_unit")
        for ((attempt=0; attempt<50; attempt++)); do
            handoff_active || break
            listeners=$(ss -Hltnp "sport = :$port") || break
            if [[ $listeners == *"127.0.0.1:$port "* && $listeners == *"pid=$pid,"* ]]; then
                break
            fi
            sleep 0.1
        done
        if (( attempt == 50 )) || ! handoff_active ||
            [[ $listeners != *"127.0.0.1:$port "* || $listeners != *"pid=$pid,"* ]]; then
            stop_handoff
            die "Websockify did not listen on 127.0.0.1:$port. See journalctl --user -u $handoff_unit."
        fi
        if [[ -n ${current_lease:-} && $(stat -c '%d:%i' -- "$runtime/lease" 2>/dev/null) != "$current_lease" ]]; then
            stop_handoff
            die 'The private desktop changed before the handoff was ready.'
        fi
        if ! save_handoff "$url" "$reason" "$recording_path" "$id" || ! handoff_active; then
            stop_handoff
            die 'Could not record the handoff.'
        fi
        # This generation belongs to the running desktop lease.
        if ! printf '%s\n' "$id" > "$runtime/last-handoff"; then
            stop_handoff
            die 'Could not record the private desktop handoff.'
        fi
    fi

    handoff_info '' "$view_only"
}

stop_handoff() {
    if handoff_active; then
        # The timer must allow a fresh lease after the human hands control back.
        [[ ! -f $runtime/lease ]] || touch -- "$runtime/lease"
        userctl stop "$handoff_unit"
    fi
    rm -f -- "$state/handoff.json"
}

release_handoff() {
    local id='' lease=''
    if [[ -r $runtime/last-handoff ]]; then id=$(current_handoff_id); fi
    if [[ $id =~ ^[a-f0-9]{32}$ ]]; then
        mkdir -p -- "$state/handoff-releases"
        lease=$(stat -c '%d:%i' -- "$runtime/lease" 2>/dev/null) || lease=''
        printf '%s\n' "$id" > "$state/last-handoff"
    fi
    stop_handoff
    if [[ $id =~ ^[a-f0-9]{32}$ ]]; then printf '%s\n' "$lease" > "$state/handoff-releases/$id"; fi
}

handoff_listener_stopped() {
    log 'ERROR The websockify listener stopped before this handoff was released.'
    exit 2
}

wait_release() {
    local deadline=-1 delay remaining id=${2:-}
    if [[ -n $1 ]]; then
        deadline=$((SECONDS + 10#$1))
    fi
    if [[ -z $id && -r $runtime/last-handoff ]]; then id=$(current_handoff_id); fi
    while :; do
        if [[ -n $id ]]; then
            # A release and a replacement can both happen between polls.
            # Check the marker and listener together under the allocation lock.
            remaining=$((deadline - SECONDS))
            if (( deadline < 0 )); then lock_desktops; else
                lock_desktops -w "$((remaining > 0 ? remaining : 0))" -E 124 || return "$?"
            fi
            if [[ -f $state/handoff-releases/$id ]]; then
                unlock_desktops
                return 0
            fi
            if ! handoff_active || [[ $(current_handoff_id) != "$id" ]]; then
                unlock_desktops
                return 2
            fi
            unlock_desktops
        elif ! handoff_active; then
            return 0
        fi
        delay=2
        if (( deadline >= 0 )); then
            remaining=$((deadline - SECONDS))
            (( remaining > 0 )) || return 124
            (( remaining >= delay )) || delay=$remaining
        fi
        sleep "$delay"
    done
}

list_handoffs() {
    local running name found=0
    lock_desktops
    running=$(live_desktops) || die 'Cannot list desktops from the systemd user manager.'
    while read -r name; do
        [[ -n $name ]] || continue
        select_desktop "$name"
        handoff_active || continue
        handoff_info "$(desktop_name "$token")"
        found=1
    done <<< "$running"
    if (( ! found )); then
        printf 'No active handoffs.\n'
    fi
}

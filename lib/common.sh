#!/usr/bin/env bash

# The CLI and Chrome wrapper have already resolved their entry point symlinks.
lib_dir=${BASH_SOURCE[0]%/*}
[[ $lib_dir == /* ]] || lib_dir=$(realpath -- "$lib_dir")
log() { printf '%s\n' "$*" >&2; }

die() {
    log "ERROR $*"
    exit 1
}

manager_runtime=/run/user/$UID
release_dir=${lib_dir%/*}
pool_socket=$manager_runtime/owndesk-manager-${release_dir##*/}.sock
pool_client=$release_dir/mcp/owndesk-mcp
pool_state() {
    if [[ -S $pool_socket ]] && "$pool_client" --pool "$pool_socket" state "$token"; then return; fi
    userctl show -p ActiveState -p Job "$unit"
}

desktop_state=$HOME/.local/state/agent-desktop
desktop_data=$HOME/.local/share/agent-desktop
width=1280
height=800
desktop_unset=(
    WAYLAND_DISPLAY GNOME_SETUP_DISPLAY GNOME_DESKTOP_SESSION_ID GNOME_SHELL_SESSION_MODE
    SESSION_MANAGER DESKTOP_AUTOSTART_ID XDG_SESSION_ID XDG_SESSION_CLASS XDG_SEAT XDG_VTNR
    DBUS_SESSION_BUS_PID DBUS_STARTER_ADDRESS DBUS_STARTER_BUS_TYPE
    GNOME_KEYRING_CONTROL GNOME_KEYRING_PID
    NO_AT_BRIDGE AT_SPI_BUS_ADDRESS GTK_MODULES
)

# GUI commands and systemd talk to different buses and use different runtime dirs.
userctl() {
    XDG_RUNTIME_DIR=$manager_runtime DBUS_SESSION_BUS_ADDRESS=unix:path=$manager_runtime/bus \
        systemctl --user "$@"
}

select_desktop() {
    token=$1
    [[ $token =~ ^[a-f0-9]{12}$ ]] || die "Invalid desktop token $token"
    unit=agent-desktop@$token.service
    runtime=$manager_runtime/agent-desktop-$token
    state=$desktop_state/$token
    data=$desktop_data/$token
    # Short enough for the Unix sockets that apps create inside it.
    scratch=/tmp/owndesk-$token
    downloads=$HOME/Downloads/owndesk/$token
    handoff_unit=agent-desktop-handoff@$token.service
}

desktop_lease() { stat -c '%d:%i' -- "$runtime/lease"; }

# SingletonLock and SingletonSocket are normally links. Only reject links along
# the path where OwnDesk writes the per-thread Chrome preferences.
require_profile_path() {
    [[ ! -L $data && ! -L $data/chrome && ! -L $data/chrome/Default &&
        ! -L $data/chrome/Default/Preferences ]] ||
        die 'Refusing a linked desktop or Chrome profile. Keep one independent profile per desktop.'
}

handoff_active() {
    local active_state=${1:-}
    if (( $# == 0 )); then
        active_state=$(userctl show -p ActiveState --value "$handoff_unit") || active_state=''
    fi
    case $active_state in
        active|activating|reloading|deactivating) return 0 ;;
        inactive|failed) return 1 ;;
        *) log "ERROR Cannot query the handoff unit $handoff_unit."; exit 2 ;;
    esac
}

# A lost viewer still belongs to the human until the matching lease is released.
handoff_pending() {
    local id lease
    if handoff_active "$@"; then return 0; fi
    [[ -e $runtime/last-handoff ]] || return 1
    id=$(<"$runtime/last-handoff")
    lease=$(desktop_lease) || die 'The private desktop stopped.'
    [[ ! $id =~ ^[a-f0-9]{32}$ || ! -r $state/handoff-releases/$id ||
        $(<"$state/handoff-releases/$id") != "$lease" ]]
}

require_agent_control() {
    if handoff_pending "$@"; then
        log 'Human takeover requires explicit release.'
        exit 3
    fi
}

# Hold this lock only to read or change allocation and reservation state; wait outside it.
lock_desktops() {
    exec {desktop_lock}>"$manager_runtime/agent-desktops.lock"
    flock "$@" "$desktop_lock"
}

unlock_desktops() {
    exec {desktop_lock}>&-
}

lock_input() {
    [[ -d $state ]] || mkdir -p -- "$state"
    exec {input_lock}>>"$state/input.lock"
    flock -x "$@" "$input_lock"
}

desktop_stopping() {
    local jobs name type
    jobs=$(userctl list-jobs --no-legend --plain "$unit") || die "Cannot query jobs for $unit."
    read -r _ name type _ <<< "$jobs"
    [[ $name == "$unit" && $type == stop ]]
}

# Sleep on an empty, private pipe with both ends open. Bash handles the
# timeout without launching a process for every tick. These checks only
# wake the systemd query and never establish readiness or retirement.
wait_runtime() {
    local phase=$1 tick timer
    exec {timer}<> <(:)
    # A wave of desktops can take a second to start. While the service
    # is still preparing its display, avoid launching systemctl every 250 ms.
    for ((tick=0; tick<200; tick++)); do
        if [[ $phase == start && -s $runtime/display ]]; then break; fi
        if [[ ! -d $runtime && ( $phase == stop || $tick -ge 3 ) ]]; then break; fi
        read -r -t .005 -u "$timer" || :
    done
    exec {timer}>&-
}

stop_desktop() {
    local invocation=${1:-} properties
    if [[ -z $invocation ]]; then invocation=$(userctl show -p InvocationID --value "$unit"); fi
    userctl stop --no-block "$unit"
    # live_desktops counts the unit until systemd finishes deactivation.
    unlock_desktops
    while :; do
        wait_runtime stop
        # A completed stop needs no invocation lookup. A restarted unit
        # still requires the original InvocationID comparison below.
        if [[ -S $pool_socket ]] && properties=$("$pool_client" --pool "$pool_socket" state "$token"); then
            case $'\n'$properties$'\n' in
                *$'\nActiveState=inactive\n'*) return 0 ;;
            esac
        fi
        properties=$(userctl show -p ActiveState -p Job -p InvocationID "$unit")
        case $'\n'$properties$'\n' in
            *$'\nActiveState=inactive\n'*) return 0 ;;
            *$'\nInvocationID='"$invocation"$'\n'*) ;;
            *) return 0 ;; # Another caller has already started a new desktop.
        esac
        [[ $'\n'$properties$'\n' != *$'\nActiveState=failed\n'* ]] ||
            die "Desktop cleanup failed. See journalctl --user -u $unit."
        [[ $'\n'$properties$'\n' != *$'\nJob=\n'* ]] || die "Could not stop $unit."
    done
}

live_desktop_units() {
    userctl list-units 'agent-desktop@*.service' --type=service \
        --state=active,activating,reloading,deactivating --plain --no-legend --no-pager | awk '{print $1}'
}

desktop_tokens() {
    sed -nE 's/^agent-desktop@([a-f0-9]{12})\.service$/\1/p'
}

live_desktops() {
    live_desktop_units | desktop_tokens
}

occupied_desktops() {
    if [[ -S $pool_socket ]] && "$pool_client" --pool "$pool_socket" occupied "$token"; then return; fi
    # Read jobs first so a start transitioning to active still counts. Match
    # the exact template, and count a queued and a live instance only once.
    local jobs units line name kind
    local -A seen=()
    jobs=$(userctl list-jobs --plain --no-legend 'agent-desktop@*.service') || return
    units=$(userctl list-units 'agent-desktop@*.service' --type=service \
        --state=active,activating,reloading,deactivating --plain --no-legend --no-pager) || return
    while read -r _ name kind _; do
        if [[ $kind == start && $name =~ ^agent-desktop@([a-f0-9]{12})\.service$ ]]; then
            seen[${BASH_REMATCH[1]}]=1
        fi
    done <<< "$jobs"
    while read -r line _; do
        if [[ $line =~ ^agent-desktop@([a-f0-9]{12})\.service$ ]]; then
            seen[${BASH_REMATCH[1]}]=1
        fi
    done <<< "$units"
    if (( ${#seen[@]} )); then printf '%s\n' "${!seen[@]}"; fi
}

desktop_name() {
    local name=$1
    if [[ -r $desktop_state/$name/thread-id ]]; then
        cat -- "$desktop_state/$name/thread-id"
    else
        printf '%s' "$name"
    fi
}

set_desktop_env() {
    unset "${desktop_unset[@]}"
    # Use the running session's choice even if the service override has changed.
    if [[ -e $runtime/openbox ]]; then
        export XDG_MENU_PREFIX='' XDG_CURRENT_DESKTOP=Openbox XDG_SESSION_DESKTOP=openbox DESKTOP_SESSION=openbox
    else
        export XDG_MENU_PREFIX=xfce- XDG_CURRENT_DESKTOP=XFCE XDG_SESSION_DESKTOP=xfce DESKTOP_SESSION=xfce
    fi
    # Keep filesystem access local and skip host removable-device monitors.
    export GIO_USE_VFS=local GVFS_DISABLE_FUSE=1 GIO_USE_VOLUME_MONITOR=unix
    export DISPLAY XAUTHORITY=$runtime/Xauthority DBUS_SESSION_BUS_ADDRESS
    export AGENT_DESKTOP_TOKEN=$token OWNDESK_DOWNLOADS=$downloads
    if [[ -d $scratch ]]; then export TMPDIR=$scratch; fi
    export XDG_RUNTIME_DIR=$runtime/xdg XDG_CACHE_HOME=$runtime/cache
    export XDG_CONFIG_HOME=$data/config XDG_STATE_HOME=$state XDG_DATA_HOME=$data/share
    export DCONF_PROFILE=$lib_dir/../config/dconf-profile GSETTINGS_BACKEND=dconf
    export XDG_CONFIG_DIRS=/etc/xdg XDG_DATA_DIRS=/usr/local/share:/usr/share
    # The current CLI can also attach to desktops started by an older release.
    if [[ $1 == prepare || -x $runtime/bin/google-chrome ]]; then
        if [[ $PATH != "$runtime/bin:"* ]]; then export PATH="$runtime/bin:$PATH"; fi
        # XFCE may open URLs through Debian's sensible-browser helper.
        export BROWSER=$runtime/bin/google-chrome
        export XDG_DATA_DIRS=$runtime/share:$XDG_DATA_DIRS
    fi
    if [[ $1 == prepare || -r $runtime/dconf-profile ]]; then
        export DCONF_PROFILE=$runtime/dconf-profile
        export XDG_CONFIG_DIRS=$runtime/config:$XDG_CONFIG_DIRS
    fi
    export XDG_SESSION_TYPE=x11
}

load_display() {
    local -a info
    [[ -r $runtime/display && -s $runtime/Xauthority ]] || return 1
    mapfile -t info < "$runtime/display" || return 1
    [[ ${info[0]:-} =~ ^:([2-9][0-9])$ && ${info[1]:-} == unix:* ]] || return 1
    DISPLAY=${info[0]}
    DBUS_SESSION_BUS_ADDRESS=${info[1]}
    set_desktop_env attach
}

describe_desktop() {
    printf 'DISPLAY=%s size=%sx%s\n' "$DISPLAY" "$width" "$height"
}

desktop_cap() {
    local config=${AGENT_DESKTOP_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/agent-desktop/config}
    # SSH, a private desktop and the user manager may inherit different XDG
    # settings. Never silently fall back to two slots over a real one-slot cap.
    if [[ -z ${AGENT_DESKTOP_CONFIG:-} && ( -n ${AGENT_DESKTOP_TOKEN:-} ||
        $config != /* || ! -f $config || ! -r $config ) ]]; then
        config=$HOME/.config/agent-desktop/config
    fi
    local value=${AGENT_DESKTOP_MAX:-} line assignment='^[[:blank:]]*MAX_DESKTOPS[[:blank:]]*=[[:blank:]]*(.*)$'
    if [[ -z $value ]]; then
        value=2
        if [[ -f $config && -r $config ]]; then
            while IFS= read -r line || [[ -n $line ]]; do
                if [[ ${line%%#*} =~ $assignment ]]; then value=${BASH_REMATCH[1]}; fi
            done < "$config"
        fi
    fi
    if [[ $value =~ ^0*([1-8])[[:blank:]]*$ ]]; then
        printf '%s\n' "${BASH_REMATCH[1]}"
    else
        log 'WARNING Invalid desktop cap. Expected 1 to 8, using 2.'
        echo 2
    fi
}

# This desktop's Chrome profile is the one new desktops copy their sign-ins from.
login_desktop_id=owndesk-login
login_desktop_token() {
    local digest
    digest=$(printf '%s' "$login_desktop_id" | sha256sum)
    printf '%s\n' "${digest:0:12}"
}

#!/usr/bin/env bash

lib_dir=$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")
log() { printf '%s\n' "$*" >&2; }

die() {
    log "ERROR $*"
    exit 1
}

manager_runtime=/run/user/$UID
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
    handoff_unit=agent-desktop-handoff@$token.service
    handoff_file=$state/handoff.json
}

handoff_active() {
    local active_state
    active_state=$(userctl show -p ActiveState --value "$handoff_unit") || {
        log "ERROR Cannot query the handoff unit $handoff_unit."
        exit 2
    }
    case $active_state in
        active|activating|reloading|deactivating) return 0 ;;
        *) return 1 ;;
    esac
}

# A lost viewer still belongs to the human until the matching lease is released.
handoff_pending() {
    local id lease
    if handoff_active; then return 0; fi
    [[ -e $runtime/last-handoff ]] || return 1
    id=$(<"$runtime/last-handoff")
    lease=$(stat -c '%d:%i' -- "$runtime/lease") || die 'The private desktop stopped.'
    [[ ! $id =~ ^[a-f0-9]{32}$ || ! -r $state/handoff-releases/$id ||
        $(<"$state/handoff-releases/$id") != "$lease" ]]
}

require_agent_control() {
    if handoff_pending; then
        log 'Human takeover requires explicit release.'
        exit 3
    fi
}

lock_desktops() {
    exec {desktop_lock}>"$manager_runtime/agent-desktops.lock"
    flock -x "$@" "$desktop_lock"
}

unlock_desktops() {
    exec {desktop_lock}>&-
}

live_desktops() {
    local output name rest
    output=$(userctl list-units 'agent-desktop@*.service' --type=service \
        --state=active,activating,reloading,deactivating --plain --no-legend --no-pager) || return
    while read -r name rest; do
        [[ $name =~ ^agent-desktop@([a-f0-9]{12})\.service$ ]] || continue
        printf '%s\n' "${BASH_REMATCH[1]}"
    done <<< "$output"
    return 0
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
    export XDG_MENU_PREFIX=xfce-
    # Keep filesystem access local and skip host removable-device monitors.
    export GIO_USE_VFS=local GVFS_DISABLE_FUSE=1 GIO_USE_VOLUME_MONITOR=unix
    export DISPLAY XAUTHORITY=$runtime/Xauthority DBUS_SESSION_BUS_ADDRESS
    export AGENT_DESKTOP_TOKEN=$token
    export XDG_RUNTIME_DIR=$runtime/xdg XDG_CACHE_HOME=$runtime/cache
    export XDG_CONFIG_HOME=$data/config XDG_STATE_HOME=$state XDG_DATA_HOME=$data/share
    export DCONF_PROFILE=$lib_dir/../config/dconf-profile GSETTINGS_BACKEND=dconf
    export XDG_CONFIG_DIRS=/etc/xdg XDG_DATA_DIRS=/usr/local/share:/usr/share
    # The current CLI can also attach to desktops started by an older release.
    if [[ -x $runtime/bin/google-chrome ]]; then
        if [[ $PATH != "$runtime/bin:"* ]]; then export PATH="$runtime/bin:$PATH"; fi
        # XFCE may open URLs through Debian's sensible-browser helper.
        export BROWSER=$runtime/bin/google-chrome
        export XDG_DATA_DIRS=$runtime/share:$XDG_DATA_DIRS
    fi
    if [[ -r $runtime/dconf-profile ]]; then
        export DCONF_PROFILE=$runtime/dconf-profile
        export XDG_CONFIG_DIRS=$runtime/config:$XDG_CONFIG_DIRS
    fi
    export XDG_CURRENT_DESKTOP=XFCE XDG_SESSION_DESKTOP=xfce XDG_SESSION_TYPE=x11 DESKTOP_SESSION=xfce
}

load_display() {
    local -a info
    [[ -r $runtime/display && -s $runtime/Xauthority ]] || return 1
    mapfile -t info < "$runtime/display" || return 1
    [[ ${info[0]:-} =~ ^:([2-9][0-9])$ && ${info[1]:-} == unix:* ]] || return 1
    DISPLAY=${info[0]}
    vnc_port=$((5900 + BASH_REMATCH[1]))
    DBUS_SESSION_BUS_ADDRESS=${info[1]}
    set_desktop_env
}

describe_desktop() {
    printf 'DISPLAY=%s size=%sx%s VNC=127.0.0.1:%s\n' "$DISPLAY" "$width" "$height" "$vnc_port"
}

read_desktop_caps() {
    local config=$1 line key value
    local assignment='^[[:blank:]]*(T3OS_MAX_DESKTOPS|WORK_MAX_DESKTOPS)[[:blank:]]*=[[:blank:]]*(.*)$'
    local cap_pattern='^0*([1-8])[[:blank:]]*$'
    local -A defaults=([T3OS_MAX_DESKTOPS]=2 [WORK_MAX_DESKTOPS]=1)
    t3os_max_desktops=${defaults[T3OS_MAX_DESKTOPS]}
    work_max_desktops=${defaults[WORK_MAX_DESKTOPS]}
    [[ -e $config || -L $config ]] || return 0
    if [[ ! -f $config || ! -r $config ]]; then
        printf 'WARNING Could not read %s. Using desktop cap defaults.\n' "$config" >&2
        return 0
    fi
    while IFS= read -r line || [[ -n $line ]]; do
        [[ ${line%%#*} =~ $assignment ]] || continue
        key=${BASH_REMATCH[1]} value=${BASH_REMATCH[2]}
        if [[ $value =~ $cap_pattern ]]; then
            value=${BASH_REMATCH[1]}
        else
            value=${defaults[$key]}
            printf 'WARNING Invalid %s in %s. Expected an integer from 1 to 8, using %s.\n' \
                "$key" "$config" "$value" >&2
        fi
        case $key in
            T3OS_MAX_DESKTOPS) t3os_max_desktops=$value ;;
            WORK_MAX_DESKTOPS) work_max_desktops=$value ;;
        esac
    done < "$config"
}

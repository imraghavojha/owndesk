#!/usr/bin/env bash
set -euo pipefail
umask 077
repo=$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")
prefix=$HOME/.local/lib/owndesk
action=install
link=true
while (( $# )); do
    case $1 in
        --prefix) prefix=${2:?Missing prefix}; shift 2 ;;
        --no-link) link=false; shift ;;
        --print-register|--uninstall) action=${1#--}; shift ;;
        *) echo 'Usage: ./install.sh [--prefix DIR] [--no-link] [--print-register|--uninstall]' >&2; exit 2 ;;
    esac
done
prefix=$(realpath -m -- "$prefix")
current=$prefix/current
cd -- "$repo"
if [[ $action == print-register ]]; then exec python3 lib/register.py print "$current"; fi
[[ $prefix =~ ^[a-zA-Z0-9_./[:blank:]-]+$ && $prefix != *$'\t'* ]] || { echo 'Unsupported prefix' >&2; exit 1; }
unit_dir=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
for protected in "$unit_dir" "$HOME/.codex" "$HOME/.claude" "$HOME/.claude-cliproxy" /usr/local/bin; do
    [[ $prefix != "$protected" && $prefix != "$protected/"* ]] || { echo "Reserved path: $prefix" >&2; exit 1; }
done
source "$repo/lib/common.sh"
# Follow the installing session's user manager and allocation lock.
manager_runtime=${XDG_RUNTIME_DIR:-$manager_runtime}
userctl() { systemctl --user "$@"; }

is_release() {
    [[ ${1##*/} =~ ^[0-9a-f]{4,64}$ && -d $1 && ! -L $1 &&
        -f $1/.complete && -f $1/systemd/agent-desktop@.service ]]
}

check_installation() {
    local running selected unit path
    running=$(occupied_desktop_units) || die 'Cannot list desktops from the systemd user manager.'
    [[ -z $running ]] || die "Stop running desktops before $action."
    if [[ -e $current || -L $current ]]; then
        if ! selected=$(readlink -- "$current") || [[ $selected == */* ]] || ! is_release "$prefix/$selected"; then
            die "Unexpected release selector: $current"
        fi
    fi
    if "$link"; then
        for unit in systemd/*; do
            path=$unit_dir/${unit##*/}
            if [[ -e $path || -L $path ]]; then
                [[ -L $path && $path -ef $current/$unit ]] || die "Unit belongs to another installation: $path"
            fi
        done
    fi
}

# One installer owns this prefix while it prepares or removes releases.
mkdir -p -- "$prefix"
exec {prefix_lock}<"$prefix"
flock -x "$prefix_lock"
lock_desktops -x
check_installation
if [[ $action == uninstall ]]; then
    if "$link"; then
        if [[ -L $unit_dir/agent-desktop-reaper.timer ]]; then userctl disable --now agent-desktop-reaper.timer; fi
        for unit in systemd/*; do rm -f -- "$unit_dir/${unit##*/}"; done
        userctl daemon-reload
    fi
    rm -f -- "$current"
    unlock_desktops
    for release in "$prefix"/*; do
        if is_release "$release"; then rm -rf -- "$release"; fi
    done
    exit 0
fi
unlock_desktops
version=$(git rev-parse --short HEAD)
release=$prefix/$version
staging=$(mktemp -d -- "$prefix/.link-XXXXXXXX")
trap 'rm -rf -- "$staging"' EXIT
if [[ ! -e $release && ! -L $release ]]; then
    mkdir -- "$release"
    trap 'rm -rf -- "$staging" "$release"' EXIT
    git archive "$version" -- AGENTS.md bin lib config mcp systemd | tar -x -C "$release"
    sed -i "s|%h/.local/lib/owndesk/current|$current|g" "$release"/systemd/*.service
    "$release/mcp/build-venv.sh"
    touch "$release/.complete"
    trap 'rm -rf -- "$staging"' EXIT
elif ! is_release "$release"; then
    echo "Incomplete release at $release" >&2; exit 1
fi
ln -s -- "$version" "$staging/current"
lock_desktops -x
check_installation
mv -Tf -- "$staging/current" "$current"
if "$link"; then
    userctl link --no-reload "$current"/systemd/*
    userctl daemon-reload
    userctl enable --now agent-desktop-reaper.timer
fi
echo "$release"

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
ctl() { systemctl --user "$@"; }
# Serialize selection and unit changes with CLI starts, including queued starts.
exec {lock}>"${XDG_RUNTIME_DIR:-/run/user/$UID}/agent-desktops.lock"
flock -x "$lock"
running=$(ctl list-units 'agent-desktop@*.service' --state=active,activating,reloading,deactivating --plain --no-legend --no-pager)
[[ -z $running ]] || { echo "Stop running desktops before $action." >&2; exit 1; }
if "$link"; then
    for unit in systemd/*; do
        path=$unit_dir/${unit##*/}
        if [[ -e $path || -L $path ]]; then
            [[ -L $path && $path -ef $current/$unit ]] || { echo "Unit belongs to another installation: $path" >&2; exit 1; }
        fi
    done
fi
if [[ $action == uninstall ]]; then
    if "$link"; then
        if [[ -L $unit_dir/agent-desktop-reaper.timer ]]; then ctl disable --now agent-desktop-reaper.timer; fi
        for unit in systemd/*; do rm -f -- "$unit_dir/${unit##*/}"; done
        ctl daemon-reload
    fi
    exit 0
fi
if [[ -e $current || -L $current ]]; then
    [[ -L $current && -f $current/.complete ]] || { echo "Unexpected release selector: $current" >&2; exit 1; }
fi
version=$(git rev-parse --short HEAD)
release=$prefix/$version
mkdir -p -- "$prefix"
staging=$(mktemp -d -- "$prefix/.link-XXXXXXXX")
trap 'rm -rf -- "$staging"' EXIT
if [[ ! -e $release && ! -L $release ]]; then
    mkdir -- "$release"
    trap 'rm -rf -- "$staging" "$release"' EXIT
    git archive HEAD -- AGENTS.md bin lib config mcp systemd | tar -x -C "$release"
    sed -i "s|%h/.local/lib/owndesk/current|$current|g" "$release"/systemd/*.service
    "$release/mcp/build-venv.sh"
    touch "$release/.complete"
    trap 'rm -rf -- "$staging"' EXIT
elif [[ -L $release || ! -f $release/.complete ]]; then
    echo "Incomplete release at $release" >&2; exit 1
fi
ln -s -- "$version" "$staging/current"
mv -Tf -- "$staging/current" "$current"
if "$link"; then
    ctl link --no-reload "$current"/systemd/*
    ctl daemon-reload
    ctl enable --now agent-desktop-reaper.timer
fi
echo "$release"

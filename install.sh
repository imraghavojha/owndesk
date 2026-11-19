#!/usr/bin/env bash
set -euo pipefail
umask 077
repo=$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")
prefix=$HOME/.local/lib/owndesk
print_only=false
while (( $# )); do
    case $1 in
        --prefix) prefix=${2:?Missing prefix}; shift 2 ;;
        --print-register) print_only=true; shift ;;
        *) echo 'Usage: ./install.sh [--prefix DIR] [--print-register]' >&2; exit 2 ;;
    esac
done
prefix=$(realpath -m -- "$prefix")
cd -- "$repo"
for protected in "$HOME/.local/lib/t3os" "$HOME/.config/systemd/user" /usr/local/bin \
                 "$HOME/.codex" "$HOME/.claude" "$HOME/.claude-cliproxy"; do
    [[ $prefix != "$protected" && $prefix != "$protected/"* ]] || { echo "Reserved path: $prefix" >&2; exit 1; }
done
current=$prefix/current
if "$print_only"; then exec python3 register.py print "$current"; fi
# Unit command paths can contain spaces. Keep specifiers and control characters out.
[[ $prefix =~ ^[a-zA-Z0-9_./[:blank:]-]+$ && $prefix != *$'\t'* ]] || { echo 'Unsupported prefix' >&2; exit 1; }
version=$(git rev-parse --short HEAD)
release=$prefix/$version
mkdir -p -- "$prefix"
exec {lock}<"$prefix"
flock -x "$lock"
staging=$(mktemp -d -- "$prefix/.link-XXXXXXXX")
created=false
cleanup() {
    if "$created"; then rm -r -- "$release"; fi
    rm -r -- "$staging"
}
trap cleanup EXIT
if [[ ! -e $release && ! -L $release ]]; then
    mkdir -- "$release"
    created=true
    git archive HEAD -- agent-desktop session '*.sh' '*.py' d-pyautogui dconf-profile chrome-launch \
        session-bus.conf libreoffice-preferences.xcu session-config xfce systemd |
        tar -x -C "$release" --exclude=tests --exclude=install.sh
    python3 - "$release" "$current" <<'PY'
from pathlib import Path
import sys
for unit in (Path(sys.argv[1]) / "systemd").glob("*.service"):
    unit.write_text(unit.read_text().replace("/usr/local/bin/agent-desktop", f'"{sys.argv[2]}/agent-desktop"'))
PY
    "$release/d-pyautogui/build-venv.sh"
    touch "$release/.complete"
elif [[ -L $release || ! -f $release/.complete ]]; then
    echo "Incomplete release at $release" >&2; exit 1
fi
ln -s -- "$version" "$staging/current"
mv -Tf -- "$staging/current" "$current"
created=false
echo "$release"

#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export PIP_DISABLE_PIP_VERSION_CHECK=1
(
    work=$(mktemp -d)
    trap 'rm -rf -- "$work"' EXIT
    cargo build --locked --release --target-dir "$work"
    install -m 0700 "$work/release/owndesk-mcp" owndesk-mcp
)

check_runtime() {
    python3 -m pip --python .venv/bin/python check
    .venv/bin/python -c \
        'import PIL, Xlib, tkinter; print("PASS Pillow, Xlib and Tkinter imports")'
}

for command in scrot xclip; do
    command -v "$command" >/dev/null || { printf 'Missing %s\n' "$command" >&2; exit 1; }
done
python3 -c 'import tkinter' 2>/dev/null || { echo 'Install python3-tk for this Python version.' >&2; exit 1; }
if [[ -f .venv/.runtime-ready ]]; then
    check_runtime
    exit
fi

# Create the venv at its final path so generated entry points survive activation.
mkdir -- .venv
trap 'rm -rf -- .venv' EXIT
trap 'exit 1' HUP INT TERM
python3 -m venv --without-pip .venv
python3 -m pip --python .venv/bin/python install -r requirements.txt

check_runtime
touch .venv/.runtime-ready
trap - EXIT

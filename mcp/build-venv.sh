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
    # Exercise the driver and populate its code cache without opening Chrome.
    if ! NODE_COMPILE_CACHE=${NODE_COMPILE_CACHE:-$HOME/.cache/owndesk/playwright} \
        timeout 20s .venv/bin/python - <<'PY'
from playwright.sync_api import sync_playwright
with sync_playwright() as driver:
    assert driver.chromium.name == "chromium"
PY
    then
        echo 'Playwright driver failed to start. Check its shared libraries, including libatomic1 on Ubuntu.' >&2
        return 1
    fi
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

# Playwright's source distribution omits the 150 MB bundled Node.
# Use only the system binary, independent of shell version managers.
install_deps=(python3 -m pip --python .venv/bin/python install --no-compile -r requirements.txt)
node=$(PATH=/usr/local/bin:/usr/bin command -v node || :)
if [[ $node && $("$node" -p 'parseInt(process.versions.node) >= 22') == true ]]; then
    "${install_deps[@]}" --no-binary=playwright
    ln -s "$node" .venv/lib/python*/site-packages/playwright/driver/
else
    "${install_deps[@]}"
    # The Linux wheel includes debugging symbols in its private Node.
    strip --strip-unneeded .venv/lib/python*/site-packages/playwright/driver/node
fi

# Cache display-dependent imports too, but skip package tests and Playwright's async API.
.venv/bin/python -m compileall -q -x '/(tests|async_api)/' .venv/lib

# These wheels also ship debug symbols. Only strip the release's own files.
strip --strip-unneeded .venv/lib/python*/site-packages/{PIL,greenlet}/*.so
check_runtime
touch .venv/.runtime-ready
trap - EXIT

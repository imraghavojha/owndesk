#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export PIP_DISABLE_PIP_VERSION_CHECK=1

check_runtime() {
    python3 -m pip --python .venv/bin/python check
    LD_LIBRARY_PATH="$PWD/.venv/lib" .venv/bin/python -c \
        'import PIL, Xlib, tkinter; print("PASS Pillow, Xlib and Tkinter imports")'
}

for command in scrot xclip; do
    command -v "$command" >/dev/null || { printf 'Missing %s\n' "$command" >&2; exit 1; }
done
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

# Ubuntu 24.04 desktops may lack Tk. Use its matching distro build on amd64.
if ! .venv/bin/python -c 'import tkinter' 2>/dev/null; then
    # shellcheck source=/dev/null
    . /etc/os-release
    [[ ${UBUNTU_CODENAME:-${VERSION_CODENAME:-}} == noble && $(dpkg --print-architecture) == amd64 ]] ||
        { echo 'Install python3-tk for this Python version.' >&2; exit 1; }
    .venv/bin/python - <<'PY'
from hashlib import sha256
from pathlib import Path
from shutil import copy2, copytree
from subprocess import run
from sysconfig import get_path
from tempfile import TemporaryDirectory

packages = {
    "p/python3-stdlib-extensions/python3-tk_3.12.3-0ubuntu1_amd64.deb":
        "33483780e4ee964a876d91fb9680f3f26da4167c7052eb28301b4abf6301c0dd",
    "b/blt/tk8.6-blt2.5_2.5.3+dfsg-7build1_amd64.deb":
        "dd015b5e0c59ed98f98333264bfcd4516149312030ba02b18c31a7940c887e5e",
}
with TemporaryDirectory(prefix="owndesk-tk-") as tmp:
    root = Path(tmp)
    extracted = root / "extracted"
    for filename, checksum in packages.items():
        package = root / Path(filename).name
        url = "https://archive.ubuntu.com/ubuntu/pool/main/" + filename
        run(["curl", "-fsSL", "--max-time", "60", url, "-o", str(package)], check=True)
        if sha256(package.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"SHA-256 mismatch for {package.name}")
        run(["dpkg-deb", "-x", package, extracted], check=True)
    source = extracted / "usr/lib/python3.12"
    target = Path(get_path("platlib"))
    copytree(source / "tkinter", target / "tkinter", dirs_exist_ok=True)
    extension, = (source / "lib-dynload").glob("_tkinter.*.so")
    copy2(extension, target)
    blt, = extracted.rglob("libBLT.2.5.so.8.6")
    copy2(blt, ".venv/lib")
PY
fi

check_runtime
touch .venv/.runtime-ready
trap - EXIT

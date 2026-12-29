#!/usr/bin/env bash
# Prepare a new installer tree. T3 OS builds the ISO and handles machine setup.
set -euo pipefail
unset CDPATH
if (( $# != 1 )); then
    echo "Usage: tools/t3os.sh NEW_DIRECTORY" >&2
    exit 2
fi
src=$(cd "$(dirname "$0")/.." && pwd)
mkdir -- "$1"
cd -- "$1"

release=https://github.com/pingdotgg/t3os/releases/download/v0.0.8/t3os.tar.gz
digest=23b54e9360157f8713462e51f52bbd2d2f4029fc00197fd7b4194a470ff929e6
curl -fsSL --retry 3 "$release" -o t3os.tar.gz
if command -v sha256sum >/dev/null; then
    echo "$digest  t3os.tar.gz" | sha256sum -c -
else
    echo "$digest  t3os.tar.gz" | shasum -a 256 -c -
fi
tar -xzf t3os.tar.gz --strip-components=1
rm t3os.tar.gz

install -m 755 "$src"/bin/{agent-capacity,agent-check,owndesk,owndesk-job} stick/root/usr/local/bin/
mkdir -p stick/root/usr/local/share/owndesk
install -m 644 "$src/LICENSE" stick/root/usr/local/share/owndesk/LICENSE
{
    echo
    sed '/^# Private desktop/,$d' "$src/AGENTS.md"
} >> stick/root/etc/t3os/AGENTS.md

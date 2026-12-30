#!/usr/bin/env bash
# Ephemeral GitHub runner only. Build one Ubuntu filesystem, use it in Docker and QEMU.
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted && $(uname -m) == x86_64 ]]
repo=$PWD
mkdir reports
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends qemu-system-x86 qemu-utils fakeroot busybox-static acl
git -C focused archive HEAD tools/Containerfile LICENSE bin | docker build -t owndesk -f tools/Containerfile -
mkdir -p "$d/app"
git -C source archive --prefix=zlib/ HEAD | tar xf - -C "$d/app"
git -C reference archive --prefix=reference/ HEAD^ | tar xf - -C "$d/app"
git -C reference diff --binary HEAD^ HEAD > "$d/fix.patch"
git -C reference diff --binary HEAD^ HEAD -- tests/test_doctor.py > "$d/onlytest.patch"
cd "$d"
cat > app/Dockerfile <<'IMAGE'
FROM owndesk
COPY --chown=ubuntu:ubuntu . .
RUN cd zlib && mkdir build && cd build && ../configure >/dev/null && make -sj2 all all64 >/dev/null
IMAGE
docker build -t prepared app
start=$SECONDS
kernel=$(apt-cache depends linux-image-virtual |awk '/Depends: linux-image-[0-9]/{print $2;exit}')
test -n "$kernel"
apt-get download "$kernel"
dpkg-deb -x "${kernel}_"*.deb dist
cp dist/boot/vmlinuz-* linux
container=$(docker create prepared)
docker export "$container" > fs.tar
docker rm "$container"
mkdir root
cp "$repo/boot/once.sh" once
# Preserve numeric owners without mounting the image or extracting files as root.
fakeroot bash -euc '
    tar --numeric-owner -C root -xf fs.tar
    install -m 755 once root/opt/once
    install -m 755 /usr/bin/busybox root/sbin/busybox
    truncate -s 3G root.raw
    mkfs.ext4 -q -F -d root root.raw
'
chmod 400 root.raw
{
    echo "build_seconds $((SECONDS-start))"
    uname -smr
    docker info --format '{{.Driver}}'
    docker image inspect --format '{{.Size}}' prepared
    qemu-system-x86_64 --version | head -1
    echo "$kernel"
    sha256sum linux
    du -B1 linux root.raw
} | tee "$repo/reports/host.txt"
# These ephemeral runners reset /dev/kvm access after the last VM exits.
# Keep runner setup out of the guest launcher.
QEMU=$(command -v qemu-system-x86_64)
export QEMU
mkdir ci
cat > ci/qemu-system-x86_64 <<'WRAPPER'
#!/usr/bin/env bash
set -eu
sudo setfacl -m "u:$USER:rw" /dev/kvm
exec "$QEMU" "$@"
WRAPPER
chmod +x ci/qemu-system-x86_64
export PATH="$PWD/ci:$PATH"
run() { timeout 60 bash "$repo/boot/runvm.sh" root.raw linux "$1"; }
# shellcheck disable=SC2016
run 'id; uname -sr; test "$(id -u)" = 1000; test -w /work; test ! -w /etc; test ! -e /sys/class/net/eth0; agent-capacity; python -m venv /work/env; env/bin/python -c "import sqlite3"; git --version' </dev/null | tee -a "$repo/reports/host.txt"
head -c 131073 /dev/urandom > sample
rc=0
run 'test ! -e env; cat; echo check >&2; exit 37' <sample >copy 2>err || rc=$?
if [[ $rc != 37 ]] || ! cmp sample copy || ! grep -qx check err; then tail -12 err; exit 1; fi
python3 -Bu "$repo/boot/direct.py" | tee "$repo/reports/direct.jsonl"

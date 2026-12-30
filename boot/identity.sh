#!/usr/bin/env bash
set -euo pipefail
version=$1
mkdir reports trial
sed "s/FROM ubuntu:24.04/FROM ubuntu:$version/" focused/tools/Containerfile |
    docker build -q -t agent-base -f - focused
git -C reference archive --prefix=source/ HEAD^ | tar -C trial -xf -
git -C reference diff --binary HEAD^ HEAD > trial/fix.diff
git -C focused apply ../boot/identity.patch
cp focused/bin/agent-check boot/identity.py trial/
printf '127.0.0.1 localhost\n' > trial/hosts
printf 'nameserver 127.0.0.1\noptions timeout:1 attempts:1\n' > trial/resolv
chmod -R a+rX trial
{
    uname -srm
    echo "Container Ubuntu $version"
    docker image inspect --format='{{.Id}}' agent-base
} > reports/host.txt
docker run --rm --network=none --hostname worker-local --cap-drop=ALL \
    --sysctl net.ipv4.ip_unprivileged_port_start=0 \
    -v "$PWD/trial:/trial:ro" -v "$PWD/trial/hosts:/etc/hosts:ro" \
    -v "$PWD/trial/resolv:/etc/resolv.conf:ro" agent-base python3 -Bu /trial/identity.py \
    2> >(tee -a reports/host.txt >&2) | tee reports/identity.jsonl

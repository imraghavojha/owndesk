#!/usr/bin/env bash
# Build from tracked files only. Neither checkout's .git or credentials go into a layer.
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted ]]
test "$(git -C source rev-parse HEAD)" = 51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf
test "$(git -C focused rev-parse HEAD)" = 37e322d9dc0ca0d213672853370e6f24d93e1155
mkdir reports
{
    uname -srm
    docker version --format '{{.Server.Version}}'
    docker info --format '{{.Driver}}'
    nproc
} | tee reports/host.txt
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
mkdir -p "$d/base" "$d/app/source"
git -C focused archive HEAD bin/agent-capacity bin/agent-check bin/owndesk LICENSE | tar -C "$d/base" -xf -
cp boot/Containerfile "$d/base/Dockerfile"
git -C source archive HEAD | tar -C "$d/app/source" -xf -
cat > "$d/app/Dockerfile" <<'IMAGE'
FROM owndesk:base AS plain
COPY --chown=ubuntu:ubuntu source /work/source
WORKDIR /work/source
RUN git init -q && git add -f . && git -c user.name=Builder -c user.email=builder.invalid commit -qm base
FROM plain AS prepared
RUN mkdir build && cd build && ../configure > /dev/null && make -sj2 all > /dev/null && make -sj2 test test64 > /tmp/results && \
    test "$(grep -c 'test OK' /tmp/results)" = 3 && git diff --exit-code
IMAGE
for mode in base plain prepared; do
    start=$SECONDS
    if [[ $mode == base ]]; then
        docker build -t owndesk:base "$d/base"
    else
        docker build -t "owndesk:$mode" --target "$mode" "$d/app"
        test "$(docker run --rm --network none "owndesk:$mode" git rev-parse 'HEAD^{tree}')" = "$(git -C source rev-parse 'HEAD^{tree}')"
    fi
    echo "$mode $((SECONDS-start)) $(docker image inspect "owndesk:$mode" --format '{{.Size}}')" | tee -a reports/host.txt
done
docker run --rm --network none --cpus 1 --memory 1g owndesk:base bash -ec '
    test "$(id -u)" -ne 0 && test "$(agent-capacity jobs)" = 1
    agent-capacity
    python -m venv .venv
    .venv/bin/python -c "import sqlite3"
    agent-check "rg --version" "git --version" "jq --version" "sqlite3 :memory: .schema"
' | tee -a reports/host.txt
python3 -Bu boot/portable.py | tee reports/portable.jsonl
test "$(wc -l < reports/portable.jsonl)" -eq 36

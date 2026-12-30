#!/usr/bin/env bash
# Run on GitHub-hosted Linux only. Each check receives the patch through stdin.
set -euo pipefail
[[ $RUNNER_ENVIRONMENT == github-hosted ]]
export PATH="$PWD/focused/bin:$PATH"
git -C focused archive HEAD tools/Containerfile LICENSE bin | docker build -t owndesk -f tools/Containerfile -
verify() {
    docker run --rm -i --network none "checks:$base" bash -ec "$1"
}
reject() {
    local rc=0
    verify "$1" < broken.patch > result || rc=$?
    if [[ $rc != 1 ]] || ! grep -qF "$2" result; then
        tail -20 result >&2
        exit 1
    fi
    printf 'Rejected %s\n' "$2"
}
(
    cd source
    base=$(git rev-parse HEAD)
    cat > Containerfile.check <<'EOF'
FROM owndesk
COPY --chown=ubuntu:ubuntu . .
RUN mkdir build && cd build && ../configure && make -j2
EOF
    git archive --add-file=Containerfile.check "$base" | docker build -t "checks:$base" -f Containerfile.check -
    sed -i 's/insufficient memory/need more memory/' zutil.c
    git diff --binary "$base" -- zutil.c > change.patch
    sed -i '1i#error invalid_change' zutil.c
    git diff --binary "$base" -- zutil.c > broken.patch
    git restore -- zutil.c
    reject 'git apply && agent-check "make -C build test"' invalid_change
    verify 'git apply && agent-check "make -C build test"' < change.patch
    verify 'git apply && make -sj2 -C build test >/dev/null && grep -aFq "need more memory" build/libz.a' < change.patch
    docker run --rm --network none "checks:$base" grep -aFq 'insufficient memory' build/libz.a
    mkdir build && (cd build && ../configure >/dev/null && make -sj2 >/dev/null)
    owndesk --copy ../check-1 bash -ec \
      'git diff --exit-code HEAD && git apply && agent-check "make -C build test"' < change.patch
    grep -aFq 'need more memory' ../check-1/repo/build/libz.a
    grep -aFq 'insufficient memory' build/libz.a
    git diff --exit-code HEAD
    echo 'Verified C edit and unchanged bases'
)
(
    cd reference
    base=$(git rev-parse HEAD^)
    test "$base" = d91fade33645dec55b5d7321facfe95b3ff8e3fc
    cat > Containerfile.check <<'EOF'
FROM owndesk
COPY --chown=ubuntu:ubuntu . .
RUN python -B tests/test_doctor.py
EOF
    git archive --add-file=Containerfile.check "$base" | docker build -t "checks:$base" -f Containerfile.check -
    git diff --binary "$base" HEAD -- tests/test_doctor.py > broken.patch
    git diff --binary "$base" HEAD > change.patch
    reject 'git apply && agent-check "python -B tests/test_doctor.py"' test_the_folder_of_vite_plus
    verify 'git apply && agent-check "python -B tests/test_doctor.py"' < change.patch
    verify 'git apply && python -B tests/test_doctor.py' < change.patch > result 2>&1
    grep -F 'Ran 50 tests' result
    echo 'Verified upstream Python fix'
)

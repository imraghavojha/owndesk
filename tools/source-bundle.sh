#!/usr/bin/env bash
# Make a self-contained Git source bundle. install.sh reads committed objects.
set -euo pipefail
export LC_ALL=C GIT_NO_REPLACE_OBJECTS=1
if (( $# < 1 || $# > 2 )); then
    echo "Usage: $0 NEW_OUTPUT_DIRECTORY [COMMIT]" >&2
    exit 2
fi
if [[ $(git rev-parse --is-shallow-repository) != false ]]; then
    echo 'A full clone is required to include both controls.' >&2
    exit 1
fi
out=$1
commit=$(git rev-parse --verify --end-of-options "${2:-HEAD}^{commit}")
version=$(git show "$commit:VERSION")
[[ $commit =~ ^[0-9a-f]{40}$ && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+-rc\.[0-9]+$ ]]
name="owndesk-$version.bundle"
mkdir -- "$out"
# Sort the reachable objects and recompute deltas on one thread so local
# repacks don't change the bundle. Keep the full history for the controls.
{
    printf '# v2 git bundle\n%s HEAD\n%s refs/heads/cloud/owndesk-release-candidate\n\n' "$commit" "$commit"
    git rev-list --objects --no-object-names "$commit" | sort -u |
        git pack-objects --stdout --threads=1 --window=10 --window-memory=0 \
            --depth=50 --compression=6 --no-reuse-object
} > "$out/$name"
git bundle verify "$out/$name" >/dev/null
printf '%s\n' "$commit" > "$out/COMMIT"
(cd -- "$out" && sha256sum "$name" | tee "$name.sha256")

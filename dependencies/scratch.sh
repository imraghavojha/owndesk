#!/bin/bash
# Run trusted checks in a disposable view of a stationary, self-contained checkout.
set -eu
root=$(pwd -P)
exec bwrap --unshare-all --die-with-parent --new-session --ro-bind / / \
    --dev /dev --proc /proc --tmpfs /tmp --setenv HOME /tmp --setenv TMPDIR /tmp \
    --overlay-src "$root" --tmp-overlay "$root" --chdir "$root" -- "$@"

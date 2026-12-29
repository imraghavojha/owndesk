#!/usr/bin/env bash
# One step per SSH login on a disposable guest.
set -euo pipefail
[[ $1 == start || $1 == check ]]
[[ $2 == stock || $2 == linger ]]
ok="trial-$2-build.service"
bad="trial-$2-exit.service"
cd "$HOME/source"
if [[ $1 == start ]]; then
    if [[ $2 == linger ]]; then
        sudo -n loginctl enable-linger "$USER"
    fi
    loginctl show-user "$USER" -p Linger
    opts=(--user --quiet -d -E PATH --expand-environment=no --service-type=exec --remain-after-exit)
    systemd-run "${opts[@]}" --unit="$ok" -p "StandardOutput=append:$PWD/$2.build-out" -p StandardError=inherit -- bash -ec '
        echo starting > "$1.started"
        sleep 24
        make test > "$1.log"
        test "$(grep -c "test OK" "$1.log")" = 3
        ./minigzip -c < zlib.h | gzip -dc | cmp - zlib.h
        echo "verified-$1" | tee "$1.done"
    ' bash "$2"
    systemd-run "${opts[@]}" --unit="$bad" -p "StandardOutput=append:$PWD/$2.exit-out" -p StandardError=inherit -- bash -ec '
        echo starting > "$1.failure-started"
        sleep 24
        echo "known-failure-$1" >&2
        exit 7
    ' bash "$2"
    for _ in {1..50}; do
        [[ ! -e $2.started || ! -e $2.failure-started ]] || break
        sleep .1
    done
    test -s "$2.started" && test -s "$2.failure-started" || exit 1
    echo "both_started $2"
    exit
fi

for unit in "$ok" "$bad"; do
    echo "$unit"
    systemctl --user show -p LoadState,ActiveState,SubState,Result,ExecMainStatus "$unit" || true
done
if [[ ! -e $2.done ]]; then
    echo "lost_after_logout $2"
    [[ $2 == stock ]]
    exit
fi
grep -Fx "verified-$2" "$2.done"
for item in "$ok:success:0" "$bad:exit-code:7"; do
    IFS=: read -r unit result code <<< "$item"
    [[ $(systemctl --user show -p Result --value "$unit") == "$result" ]]
    [[ $(systemctl --user show -p ExecMainStatus --value "$unit") == "$code" ]]
done
grep -Fx "verified-$2" "$2.build-out"
grep -Fx "known-failure-$2" "$2.exit-out"
systemctl --user stop "$ok"
systemctl --user reset-failed "$bad"
echo "jobs_verified $2"

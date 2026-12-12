#!/usr/bin/env bash
# Only a manual launch on the test branch with a synthetic disposable user.
set -euo pipefail
[[ $GITHUB_EVENT_NAME == workflow_dispatch && $GITHUB_REPOSITORY == imraghavojha/owndesk ]]
[[ $GITHUB_REF_NAME == cloud/owndesk-luna && $GITHUB_RUN_ID =~ ^[0-9]+$ ]]
home=/home/odverify
uid=$(id -u odverify)
user=(sudo -u odverify env -i HOME="$home" XDG_RUNTIME_DIR="/run/user/$uid" PATH=/usr/bin:/bin)
state() {
    "${user[@]}" systemctl --user show verify.service -p ActiveState --value
}
if [[ $1 == finish ]]; then
    for ((i=0; i<180; i++)); do
        [[ $(state) == activating ]] || break
        sleep 2
    done
    "${user[@]}" cat "$home/verify.log"
    mkdir -p reports
    "${user[@]}" cat "$home/results/players.jsonl" > reports/players.jsonl
    [[ $(state) == inactive && $(wc -l < reports/players.jsonl) == 12 ]]
    exit
fi
n=$(($(cat "$RUNNER_TEMP/turn" 2>/dev/null || echo 0)+1))
[[ $n -le 18 ]]
echo "$n" > "$RUNNER_TEMP/turn"
echo "turn=$n" >> "$GITHUB_OUTPUT"
path=cases/$GITHUB_RUN_ID/$n.json
# Fetch committed case data only. Never check out or execute another branch.
for ((i=0; i<108; i++)); do
    [[ $(state) == activating ]] || exit 1
    if git fetch --quiet --no-tags --depth=1 https://github.com/imraghavojha/owndesk.git refs/heads/cloud/owndesk-luna-cases &&
            git cat-file -e "FETCH_HEAD:$path" 2>/dev/null; then
        [[ $(git cat-file -s "FETCH_HEAD:$path") -le 64000 ]]
        git cat-file blob "FETCH_HEAD:$path" | "${user[@]}" tee "$home/input/partial" >/dev/null
        "${user[@]}" mv "$home/input/partial" "$home/input/$n.json"
        break
    fi
    sleep 5
done
for ((i=0; i<195; i++)); do
    if "${user[@]}" test -f "$home/output/$n.json"; then
        "${user[@]}" cat "$home/output/$n.json" > "$RUNNER_TEMP/observation.json"
        if jq -e '.final' "$RUNNER_TEMP/observation.json" > /dev/null; then
            echo 'FINISHED=1' >> "$GITHUB_ENV"
        fi
        exit
    fi
    [[ $(state) == activating ]] || exit 1
    sleep 1
done
exit 1

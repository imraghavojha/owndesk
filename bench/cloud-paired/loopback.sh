#!/usr/bin/env bash
# Only from vm.sh on a disposable runner. Use a separate socket, key pair and
# daemon for each new test user. Do not touch the machine's SSH configuration.
set -euo pipefail
arm=$1
seed=$2
[[ $arm =~ ^(own|opt|t3)$ && $seed =~ ^[0-9]{1,9}$ && $UID != 0 ]]
[[ ${RUNNER_ENVIRONMENT:-} == github-hosted || ${PAIRED_DISPOSABLE_VM:-} == yes ]]
user=lab$arm
home=/home/$user
[[ $(getent passwd "$user" | cut -d: -f6) == "$home" ]]
[[ -x /usr/sbin/sshd ]]
[[ -d /run/sshd ]] || sudo install -d -o root -g root -m755 /run/sshd
scratch=$(mktemp -d)
port=42137
unit=paired-ssh-$seed-$arm.service
umask 077
for key in host client; do
    ssh-keygen -q -t ed25519 -N '' -C disposable -f "$scratch/$key"
done
printf '[127.0.0.1]:%s %s\n' "$port" "$(<"$scratch/host.pub")" > "$scratch/known"
printf '%s\n' "$(<"$scratch/client.pub")" | sudo -u "$user" tee "$home/paired.pub" >/dev/null
cat > "$scratch/config" <<EOF
Port $port
ListenAddress 127.0.0.1
HostKey $scratch/host
PidFile $scratch/pid
UsePAM yes
AllowUsers $user
AuthorizedKeysFile $home/paired.pub
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
DisableForwarding yes
PermitTTY no
PermitUserEnvironment no
UseDNS no
EOF
sudo /usr/sbin/sshd -t -f "$scratch/config"
sudo systemd-run --quiet --collect --unit="$unit" -p Type=exec -p RuntimeMaxSec=180 \
    -p IPAddressAllow=localhost -p IPAddressDeny=any -- /usr/sbin/sshd -D -e -f "$scratch/config"
trap 'sudo systemctl stop "$unit"' EXIT
for _ in {1..50}; do
    if ss -H -lnt "src 127.0.0.1 sport = :$port" | grep -q .; then break; fi
    sleep .1
done

modes=(ssh ssh-scoped)
if (( seed % 2 )); then modes=(ssh-scoped ssh); fi
status=0
for mode in "${modes[@]}"; do
    command="/usr/bin/python3 -B lab/scope_probe.py $mode $arm"
    if [[ $mode == ssh-scoped ]]; then
        command="systemd-run --user --scope --quiet -- $command"
    fi
    # PAM starts the session. Use no agent, interactive prompts or real login data.
    if ! timeout 70 ssh -nT -F /dev/null -p "$port" -i "$scratch/client" \
        -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none -o ConnectTimeout=5 \
        -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$scratch/known" \
        "$user@127.0.0.1" "cd $home && $command" > "$scratch/row"; then
        status=1
    fi
    if jq -se 'length == 1 and .[0].event == "placement"' "$scratch/row" >/dev/null; then
        jq -c --argjson seed "$seed" '. + {seed:$seed}' "$scratch/row" >> "reports/$arm.jsonl"
    else
        jq -nc --arg mode "$mode" --arg arm "$arm" --argjson seed "$seed" \
            '{event:"placement",mode:$mode,arm:$arm,seed:$seed,ok:false,error:"ssh-session"}' >> "reports/$arm.jsonl"
        status=1
    fi
done
exit "$status"

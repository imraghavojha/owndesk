#!/usr/bin/env bash
# Disposable ubuntu.sh guest only. Bind one loopback sshd, with throwaway keys
# and no forwarding, to reproduce an actual pam_systemd login outside user@.
set -euo pipefail
account=odverify
home=/home/$account
uid=$(id -u "$account")
runtime=/run/user/$uid
[[ $UID != 0 && $uid != 0 && -x /usr/sbin/sshd && $(cat /proc/1/comm) == systemd ]]
as_user=(sudo -u "$account" env -i HOME="$home" USER="$account" LOGNAME="$account" PATH=/usr/bin:/bin
         LANG=C.UTF-8 XDG_RUNTIME_DIR="$runtime" DBUS_SESSION_BUS_ADDRESS="unix:path=$runtime/bus")
"${as_user[@]}" test -f "$home/.config/systemd/user/verify.service"
"${as_user[@]}" test -f "$home/src/tests/verify/unattended.py"
"${as_user[@]}" mkdir -m 0700 "$home/.ssh"
keys=$(sudo mktemp -d /run/owndesk-sshd.XXXXXXXX)
unit=owndesk-verify-sshd.service
cleanup() {
    sudo systemctl stop "$unit" >/dev/null 2>&1 || :
    sudo rm -f -- "$keys"/host{,.pub} "$keys/pid"
    sudo rmdir -- "$keys"
    "${as_user[@]}" rm -f -- "$home/.ssh/"{key,key.pub,config,known_hosts,mismatch}
    "${as_user[@]}" rmdir -- "$home/.ssh"
}
trap cleanup EXIT
port=$(python3 -IS -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
sudo ssh-keygen -q -t ed25519 -N '' -f "$keys/host"
"${as_user[@]}" ssh-keygen -q -t ed25519 -N '' -f "$home/.ssh/key"
sudo awk -v port="$port" '{print "[127.0.0.1]:" port, $1, $2}' "$keys/host.pub" |
    "${as_user[@]}" tee "$home/.ssh/known_hosts" >/dev/null
sudo awk -v port="$port" '{print "[127.0.0.1]:" port, $1, $2}' "$home/.ssh/key.pub" |
    "${as_user[@]}" tee "$home/.ssh/mismatch" >/dev/null
"${as_user[@]}" tee "$home/.ssh/config" >/dev/null <<CONF
Host od-mismatch
    UserKnownHostsFile ~/.ssh/mismatch
    GlobalKnownHostsFile /dev/null
Host od-pilot od-mismatch
    HostName 127.0.0.1
    Port $port
    User $account
    IdentityFile ~/.ssh/key
    IdentitiesOnly yes
    BatchMode yes
    StrictHostKeyChecking yes
    UpdateHostKeys no
CONF
# sudo can retain the runner's group-write umask. Keep OpenSSH StrictModes enabled.
"${as_user[@]}" chmod 0700 "$home"
"${as_user[@]}" chmod 0600 "$home/.ssh/"{config,known_hosts,mismatch,key,key.pub}
sudo mkdir -p /run/sshd
sudo systemd-run --quiet --unit="$unit" --collect --service-type=exec -p RuntimeMaxSec=600 \
    /usr/sbin/sshd -D -f /dev/null -h "$keys/host" -p "$port" -o ListenAddress=127.0.0.1 \
    -o PidFile="$keys/pid" -o UsePAM=yes -o DisableForwarding=yes -o AllowUsers="$account" \
    -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o AuthorizedKeysFile=.ssh/key.pub
if ! "${as_user[@]}" python3 -IB "$home/src/tests/verify/unattended.py"; then
    sudo journalctl -u "$unit" --no-pager -o cat |
        grep -Eo 'Server listening|bad ownership or modes|Authentication refused|not allowed|Accepted publickey|Failed publickey|Connection closed|Permission denied|fatal:' |
        sort | uniq -c || :
    exit 1
fi

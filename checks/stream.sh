#!/usr/bin/env bash
# Use the local account's sshd in inetd mode on a private pipe. No port or server is left open.
set -euo pipefail
tools=$(realpath -e -- "$1")
repo=$(realpath -e -- "$2")
d=$(mktemp -d);trap 'rm -rf -- "$d"' EXIT;cd "$d";umask 077
ssh-keygen -q -t ed25519 -N '' -f host -C disposable
ssh-keygen -q -t ed25519 -N '' -f key -C disposable
echo "local $(cat host.pub)" > known_hosts
cat > config <<EOF
HostKey $d/host
AuthorizedKeysFile $d/key.pub
PermitRootLogin no
StrictModes no
UsePAM no
AuthenticationMethods publickey
DisableForwarding yes
PermitTTY no
PermitUserRC no
LogLevel ERROR
Subsystem sftp internal-sftp
EOF
cat > client <<EOF
Host local
    IdentityFile $d/key
    IdentitiesOnly yes
    BatchMode yes
    ProxyCommand /usr/sbin/sshd -i -f $d/config -e
    UserKnownHostsFile $d/known_hosts
    StrictHostKeyChecking yes
    ControlMaster auto
    ControlPersist 60
    ControlPath $d/socket
EOF
close_test_ssh() { if test -S socket; then ssh -F client -O exit local >/dev/null 2>&1||:;fi; rm -rf -- "$d"; }
trap close_test_ssh EXIT

timeout 10 ssh -F client local true </dev/null
change=ef47bd50154a4e56a5189a71fbbe90059a343e8f
git clone -q --no-checkout --shared "$repo" receive
git -C receive checkout -qf --detach "$change^"
git -C receive diff --binary HEAD "$change" > good
git -C receive diff --binary HEAD "$change" -- tests/test_doctor.py > bad
echo receiver > receive/local
git -C receive add local
echo unrelated >> receive/local
before=$(git -C receive write-tree)
suite='cd tests && python3 -B -m unittest test_doctor.OrphanTests.test_the_folder_of_vite_plus_does_not_make_a_program_a_dev_server'
printf -v start 'cd %q && %q --combine' "$d/receive" "$tools/agent-check"
printf -v end '%q' "$suite"
trial() {
    local method=$1 file=$2 name rc=0 begin finish
    begin=$(date +%s%N)
    case $method in
        copy)
            scp -q -F client "$file" "local:$d/upload"
            ssh -F client local "trap 'rm -f $d/upload' EXIT; $start ../upload -- -j 1 $end" </dev/null > checked.diff 2>log || rc=$?
            test ! -e upload
            ;;
        stream|fd)
            name=-
            if [[ $method == fd ]]; then name=/dev/stdin; fi
            ssh -F client local "$start $name -- -j 1 $end" < "$file" > checked.diff 2>log || rc=$?
            ;;
    esac
    finish=$(date +%s%N)
    if [[ $file == good ]];then
        if [[ $rc != 0 ]] || ! cmp "$file" checked.diff;then tail -5 log >&2;return 1;fi
    else
        if [[ $rc != 1 || -s checked.diff ]] || ! grep -qF test_the_folder_of_vite_plus log;then tail -5 log >&2;return 1;fi
    fi
    [[ $(git -C receive write-tree) == "$before" && $(tail -1 receive/local) == unrelated ]]
    printf '{"method":"%s","input":"%s","ns":%d,"exit":%d,"bytes":%d}\n' "$method" "$file" "$((finish-begin))" "$rc" "$(wc -c <checked.diff)"
}
for methods in 'copy stream fd' 'fd stream copy' 'stream fd copy' 'copy fd stream' 'fd copy stream' 'stream copy fd'; do
    for input in good bad; do
        for method in $methods; do trial "$method" "$input"; done
    done
done

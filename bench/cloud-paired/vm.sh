#!/usr/bin/env bash
# shellcheck disable=SC2016 # Delayed expansion inside the disposable account.
# One run per clean Ubuntu VM. Do not reuse accounts, profiles or T3OS state.
set -euo pipefail
cd -- "$(dirname -- "$0")/../.."
source /etc/os-release
[[ $ID == ubuntu && ( $VERSION_ID == 24.04 || $VERSION_ID == 26.04 ) && $UID != 0 && $(cat /proc/1/comm) == systemd ]]
[[ $VERSION_ID == "$(jq -er '.ubuntu // "24.04"' bench/cloud-paired/plan.json)" ]]
[[ ${RUNNER_ENVIRONMENT:-} == github-hosted || ${PAIRED_DISPOSABLE_VM:-} == yes ]]
[[ -r /sys/fs/cgroup/cgroup.controllers ]]
[[ $1 =~ ^[0-9]{1,9}$ ]]
for account in labt3 labbox; do
    if id "$account" &>/dev/null || [[ -e /home/$account ]]; then
        echo 'Start on a fresh VM.' >&2
        exit 1
    fi
done
[[ ! -e /tmp/t3os-spaces && ! -e /usr/local/lib/t3os && ! -e /etc/xdg/t3os ]]
candidate=$(git rev-parse HEAD)
t3=$(jq -er .t3 bench/cloud-paired/plan.json)
work=$(mktemp -d)
git clone --quiet --depth=1 -b v0.0.8 https://github.com/pingdotgg/t3os.git "$work/t3os"
[[ $(git -C "$work/t3os" rev-parse HEAD) == "$t3" ]]
mkdir -p reports
cpus=$(lscpu -p=CPU,CORE | awk -F, '!/^#/ && !seen[$2]++ && n<2 {a[n++]=$1} END {if(n!=2) exit 1; print a[0] "," a[1]}')
chrome=$(/usr/bin/google-chrome-stable --version)
digest=$(sha256sum /opt/google/chrome/chrome | cut -d' ' -f1)
jq -nc --arg kernel "$(uname -r)" --arg cpu "$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-)" \
    --arg cpus "$cpus" --arg chrome "$chrome" --arg digest "$digest" --arg image "${ImageVersion:-manual}" \
    --arg ubuntu "$VERSION_ID" --arg candidate "$candidate" --arg t3 "$t3" --arg harness "$(git rev-parse HEAD)" --arg run "${GITHUB_RUN_ID:-manual}" \
    --argjson seed "$1" --arg suite "$(jq -er .suite bench/cloud-paired/plan.json)" \
    '{event:"host",ubuntu:$ubuntu,kernel:$kernel,cpu:$cpu,cpus:$cpus,chrome:$chrome,chrome_sha256:$digest,image:$image,lifecycle:"fresh",
      candidate:$candidate,t3:$t3,harness:$harness,run:$run,seed:$seed,suite:$suite}' | tee reports/host.jsonl
systemd-run --version
systemd-run --help | grep expand-environment
ls -l /usr/bin/google-chrome*
df -h .

lab=$PWD/bench/cloud-paired
seed=$1
jq -e '.suite == "combined" and .candidate == "HEAD" and .openbox and .paired_only' "$lab/plan.json" >/dev/null

# A common Ubuntu base. No OS installer, global user units, tailnet, agents,
# credentials, sysctls or Chrome policies. Only the disposable account slices are capped.
sources=/etc/apt/sources.list.d/ubuntu.sources
if [[ ! -s $sources ]]; then sources=/etc/apt/sources.list; fi
apt=(sudo apt-get -o "Dir::Etc::sourcelist=$sources" -o Dir::Etc::sourceparts=- -o Acquire::Retries=3)
"${apt[@]}" update -qq
"${apt[@]}" install -y -qq --no-install-recommends \
    cargo rustc libatomic1 dbus-user-session dbus-daemon dbus-x11 libglib2.0-bin at-spi2-core \
    libxres1 xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar dconf-cli \
    tigervnc-standalone-server tigervnc-tools xauth xclip x11-xserver-utils scrot \
    xdotool wmctrl x11-utils imagemagick mousepad iproute2 fonts-noto-cjk fonts-noto-color-emoji \
    python3-venv python3-pip python3-tk python3-dbus python3-gi gir1.2-gtk-3.0 gir1.2-atspi-2.0 \
    openbox tint2 feh xterm python3-pyatspi python3-pil fonts-noto-core fonts-noto-mono \
    fonts-liberation2 fonts-dejavu-core fonts-dejavu-mono
[[ $(sha256sum /opt/google/chrome/chrome | cut -d' ' -f1) == "$digest" ]]
dpkg-query -W -f='${Package}=${Version}\n' systemd python3 tigervnc-standalone-server openbox tint2 \
    libxres1 xfce4-session xfwm4 xdotool google-chrome-stable mousepad | jq -Rsc '{event:"versions",packages:split("\n")[:-1]}' | tee -a reports/host.jsonl

# Only the paths the official space daemon, panel and Chrome wrapper reference
# lexically. Do not replace an existing installation.
root=$work/t3os/stick/root
[[ ! -e /usr/local/bin/t3os-space && ! -e /usr/local/bin/google-chrome ]]
for path in etc/xdg/t3os usr/local/lib/t3os/{desktop_mcp.py,wait_button.py,panel,release} \
        usr/local/bin/{t3os-space,google-chrome} usr/local/share/{t3os,fonts/t3os,themes/t3os}; do
    [[ ! -e /$path ]]
    sudo mkdir -p "/$(dirname "$path")"
    sudo cp -R "$root/$path" "/$path"
    sudo chmod -R u=rwX,go=rX "/$path"
    diff -qr "$root/$path" "/$path"
done
# Use upstream's own Openbox transformation, without the rest of its setup.
sed -n '/^sed -e /,/^  \/etc\/xdg\/openbox\/rc.xml /p' "$root/usr/local/sbin/t3os-desktop-setup" > "$work/openbox"
# Last command redirects directly to /etc/xdg/t3os. Generate as the ordinary user.
sed -i 's| >/etc/xdg/t3os/openbox-rc.xml||' "$work/openbox"
bash -e "$work/openbox" > "$work/openbox-rc.xml"
grep -q '<name>t3os</name>' "$work/openbox-rc.xml"
sudo install -m644 "$work/openbox-rc.xml" /etc/xdg/t3os/
command -v Xvnc vncpasswd
[[ ! -e /dev/dri/renderD128 ]] || { echo 'Requires software-rendering VM'; exit 1; }

git bundle create "$work/owndesk.bundle" HEAD
order=$(python3 "$lab/schedule.py" "$seed")
echo "Seed $seed, sequence $order"
echo "$order" | jq -Rc '{event:"order",arms:split(" ")}' >> reports/host.jsonl
as_lab() {
    (cd / && sudo -u "$account" env -i HOME="$home" USER="$account" LOGNAME="$account" LANG=C.UTF-8 \
        PATH="$home/.local/bin:/usr/local/bin:/usr/bin:/bin" XDG_RUNTIME_DIR="/run/user/$uid" \
        XDG_CONFIG_HOME="$home/.config" XDG_CACHE_HOME="$home/.cache" XDG_DATA_HOME="$home/.local/share" \
        XDG_STATE_HOME="$home/.local/state" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" "$@")
}

# Complete provisioning before any timed trial.
for arm in $order; do
    account=lab$arm
    home=/home/$account
    sudo useradd -m -s /bin/bash "$account"
    uid=$(id -u "$account")
    sudo loginctl enable-linger "$account"
    sudo systemctl start "user@$uid.service"
    as_lab mkdir -p "$home"/{.config/systemd/user,.local/bin,Downloads,lab}
    as_lab systemctl --user import-environment HOME USER LOGNAME PATH XDG_RUNTIME_DIR DBUS_SESSION_BUS_ADDRESS \
        XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME XDG_STATE_HOME LANG
    as_lab systemctl --user start dbus.socket
    git archive HEAD:bench/cloud-paired -- '*.py' plan.json | as_lab tar -C "$home/lab" -x
    # The installer links the user units and reloads this account's manager.
    # Write the combined arm's drop-in before that reload, never in a control.
    dropin="$home/.config/systemd/user/agent-desktop@.service.d"
    if [[ $arm == box ]]; then
        command -v openbox
        as_lab mkdir -p "$dropin"
        printf '%s\n' '[Service]' 'Environment=OWNDESK_SESSION=openbox' |
            as_lab tee "$dropin/10-paired.conf" >/dev/null
    else
        as_lab test ! -e "$dropin"
    fi
    if [[ $arm == t3 ]]; then
        as_lab mkdir -p "$home/.config/t3os"
        # A random one-VM VNC secret is created and consumed privately.
        as_lab bash -c 'umask 077; openssl rand -hex 4 | vncpasswd -f > "$HOME/.config/t3os/vncpasswd"'
        tar -C "$root/etc" -cf - gtk-3.0/settings.ini gtk-4.0/settings.ini \
            systemd/user/t3os-{display,panel,wm,spaced}.service systemd/user/t3os-space-.slice.d | \
            as_lab tar -xf - -C "$home/.config"
        as_lab dbus-run-session -- gsettings set org.gnome.desktop.interface color-scheme prefer-dark
        if ! command -v magick >/dev/null; then
            # Noble packages ImageMagick 6. Only the main wallpaper uses the new command name.
            as_lab ln -s /usr/bin/convert "$home/.local/bin/magick"
        fi
        as_lab systemctl --user daemon-reload
    else
        revision=$candidate
        as_lab tee "$home/source.bundle" < "$work/owndesk.bundle" >/dev/null
        as_lab git clone -q "$home/source.bundle" "$home/src"
        as_lab git -C "$home/src" checkout --detach -q "$revision"
        [[ $(as_lab git -C "$home/src" rev-parse HEAD) == "$revision" ]]
        as_lab bash -c 'cd "$HOME/src" && ./install.sh --client none'
        as_lab systemctl --user is-active agent-desktop-reaper.timer
        current=$(as_lab systemctl --user show -p Environment --value agent-desktop@000000000000.service)
        if [[ $arm == box ]]; then
            [[ $current == OWNDESK_SESSION=openbox ]]
            selected=openbox
        else
            [[ $current != *OWNDESK_SESSION=* ]]
            selected=xfce
        fi
        jq -nc --arg arm "$arm" --arg session "$selected" \
            '{event:"session",arm:$arm,session:$session}' >> reports/host.jsonl
        as_lab bash -ec 'cd "$HOME/src"
        for file in bin/agent-desktop lib/* mcp/{front.rs,server.py,worker.py,tool.json}; do
            cmp "$file" "$HOME/.local/lib/owndesk/current/$file"
        done
        cd "$HOME/.local/lib/owndesk/current/mcp/.venv"
        node=(lib/python*/site-packages/playwright/driver/node)
        version=$("${node[0]}" --version)
        kind=bundled
        if [[ -L ${node[0]} ]]; then kind=system; fi
        printf "%s %s\n" "$kind" "$version"' |
            jq -Rc 'split(" ") | {event:"driver",source:.[0],node:.[1]}' >> reports/host.jsonl
    fi
    # Private desktop component files only. Shared distro packages and
    # Chrome are common to both arms and no generated profiles exist yet.
    if [[ $arm == t3 ]]; then
        paths=(/usr/local/lib/t3os /usr/local/bin/{t3os-space,google-chrome} /etc/xdg/t3os
               /usr/local/share/{t3os,fonts/t3os,themes/t3os} "$home/.config/systemd/user")
    else
        paths=("$home/.local/lib/owndesk/current/.")
    fi
    bytes=$(as_lab du -sb -- "${paths[@]}" | awk '{total+=$1} END {print total}')
    jq -nc --arg arm "$arm" --argjson bytes "$bytes" '{event:"component",arm:$arm,bytes:$bytes}' >> reports/host.jsonl
    sudo systemctl set-property --runtime "user-$uid.slice" "AllowedCPUs=$cpus" CPUQuota=200% \
        MemoryMax=6G MemorySwapMax=0 IPAddressDeny=any IPAddressAllow=localhost
done

status=0
for arm in $order; do
    account=lab$arm
    home=/home/$account
    uid=$(id -u "$account")
    echo "Running $arm"
    revision=$t3
    if [[ $arm != t3 ]]; then revision=$(as_lab git -C "$home/src" rev-parse HEAD); fi
    jq -nc --arg arm "$arm" --arg rev "$revision" '{event:"release",arm:$arm,sha:$rev}' >> reports/host.jsonl
    [[ $(sha256sum /opt/google/chrome/chrome | cut -d' ' -f1) == "$digest" ]]
    if [[ $arm == t3 ]]; then
        as_lab systemd-run --user --quiet --wait --collect --pipe -- /bin/bash -ec \
            'systemd-run --user --collect --expand-environment=no --slice=t3os-space-1.slice -E DISPLAY=:101 -- /usr/bin/true'
        as_lab systemctl --user start t3os-{display,wm,panel,spaced}
        for _ in {1..100}; do
            [[ -S /tmp/t3os-spaces/ctl.sock ]] && as_lab t3os-space list && break
            sleep .1
        done
        as_lab systemctl --user is-active t3os-{display,wm,panel,spaced}
    fi
    sudo /usr/bin/python3 -I "$lab/observe.py" "$arm" "$seed" || status=1
    if as_lab test -f "$home/results.jsonl"; then
        as_lab cat "$home/results.jsonl" > "reports/$arm.jsonl"
    else
        status=1
    fi
    # Finish with the reconnect test. T3 OS retains keyed spaces for 30 minutes.
    # shellcheck disable=SC2024 # The runner owns the host reports directory.
    sudo /usr/bin/python3 -I "$lab/observe.py" "$arm" "$seed" live \
        > "reports/$arm-live.jsonl" || status=1
    if [[ $arm == t3 ]]; then
        sudo journalctl -o cat --no-pager "_UID=$uid" _SYSTEMD_USER_UNIT=t3os-spaced.service | \
            grep -E 'failed|[Ff]ailed|denied|[Ee]rror|not found|not supported|[Tt]imed out' | tail -20 || :
        as_lab systemctl --user stop t3os-{spaced,panel,wm,display}
    fi
    if [[ $arm == box ]]; then
        # Extra acceptance checks, excluded from the comparison totals.
        as_lab systemd-run --user --quiet --scope -- /usr/bin/python3 -IB \
            "$home/src/bench/cloud-paired/manager_probe.py" > reports/manager.jsonl || status=1
        for probe in --profiles --temporary --wait-window; do
            as_lab systemd-run --user --quiet --scope -- /usr/bin/python3 -IB \
                "$home/src/bench/cloud-paired/host_replay.py" --native-keys --rounds 1 "$probe" \
                >> "reports/probes.jsonl" || status=1
        done
    fi
    # Stop only the dedicated account we created on this disposable VM.
    sudo loginctl disable-linger "$account"
    sudo systemctl stop "user@$uid.service"
done
sha256sum reports/*.jsonl
exit "$status"

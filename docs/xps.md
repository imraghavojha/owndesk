# OwnDesk 0.1.0-rc.3 on an XPS

This is a manual, per-user installation. Testing used GitHub-hosted Ubuntu. XPS hardware remains unverified. Keep your working installation and an offline backup until you have verified this candidate. The commands assume Bash, the default prefix and the default XDG configuration location.

## Check the machine

Use 64-bit Ubuntu 24.04 on x86, a normal login with a systemd user manager, cgroup v2, and Google Chrome Stable from Google's Debian package. The private sessions run X11 even on a Wayland host. Installer and registration commands run as your own user. Only package installation needs sudo.

```bash
. /etc/os-release
echo "$ID $VERSION_ID $(uname -m)"
systemctl --user show -p Version
cat /sys/fs/cgroup/cgroup.controllers
google-chrome-stable --version
free -h
swapon --show
df -h "$HOME"
```

Expect `ubuntu 24.04 x86_64`, a working user manager and the memory controller. Leave room for Chrome and the host. The desktop pool has a 5 GiB ceiling, each service has 2 GiB MemoryHigh and 2.75 GiB MemoryMax. The default pool admits two desktops. Start with one on a tight machine. Limits permit reclaim and swapping. An unresponsive desktop under severe pressure can still lose work.

Install missing dependencies. Chrome must already be installed separately. Mousepad, LibreOffice and Poppler are included for document tasks.

```bash
sudo apt-get update
sudo apt-get install --no-install-recommends \
  git cargo rustc build-essential python3-venv python3-pip libatomic1 libxres1 python3-tk python3-gi python3-dbus \
  mousepad libreoffice-calc libreoffice-gtk3 fonts-liberation fonts-noto-cjk poppler-utils \
  gir1.2-gtk-3.0 gir1.2-atspi-2.0 dbus-user-session dbus-daemon libglib2.0-bin dconf-cli at-spi2-core \
  xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar \
  tigervnc-standalone-server novnc websockify iproute2 xauth xdotool wmctrl xclip \
  x11-utils x11-xserver-utils scrot imagemagick ffmpeg galculator
```

The bundle contains Git source and both reference revisions. Installation builds the locked Rust supervisor and a Python virtual environment. Allow network access for Cargo and pip. Playwright connects to installed Google Chrome. The checksum covers the source bundle. OS packages, downloads and the compiled machine code can differ between machines.

## Verify and clone

Download and extract the `owndesk-source` Actions artifact in an empty directory. Compare its commit and SHA-256 to the separately supplied review record. A checksum shipped alongside a file cannot authenticate its origin by itself. After the artifact expires, run `tools/source-bundle.sh NEW_DIRECTORY` in a full clone checked out at the reviewed commit. This uses that release's packing settings. See the [rc.3 example](round2.md).

```bash
bundle=owndesk-0.1.0-rc.3.bundle
sha256sum -c "$bundle.sha256"
cat COMMIT
git bundle list-heads "$bundle"
src="$PWD/owndesk-0.1.0-rc.3"
git clone "$bundle" "$src"
test "$(git -C "$src" rev-parse HEAD)" = "$(cat COMMIT)"
git -C "$src" fsck --full --strict
```

Stop if any check fails. Keep the checkout at this revision. The installer reads the Git objects at HEAD. A download of GitHub's source ZIP lacks these objects.

## Back up before an upgrade

Use your previous installer if you have a custom prefix. Save open work, end recordings, finish any login or human takeover, release control explicitly and exit agent clients. For every running ID shown by `agent-desktop list`, use `AGENT_DESKTOP_ID='that ID' agent-desktop stop`. Do this only when that desktop's work is saved. Check that no desktop or handoff unit is running or starting and no application is using its private profile. Never archive a live Chrome directory. Do not run prune during the upgrade.

```bash
prefix="$HOME/.local/lib/owndesk"
systemctl --user list-units --plain --no-legend 'agent-desktop@*.service' 'agent-desktop-handoff@*.service'
readlink "$prefix/current"
```

On a first install with no previous OwnDesk files, skip the backup commands. For an upgrade, keep a copy on private encrypted storage. The archive contains sign-in data. Do not upload it, include it in support logs or put it in the checkout. The example uses a private directory under your home. Keep any nondefault configuration and original source separately.

```bash
umask 077
backup=$(mktemp -d "$HOME/owndesk-backup.XXXXXXXX")
readlink "$prefix/current" > "$backup/previous"
(
  set -eu
  cd "$HOME"
  paths=()
  for path in .local/share/agent-desktop .local/state/agent-desktop .config/agent-desktop
  do
    if [[ -e $path ]]; then paths+=("$path"); fi
  done
  if (( ${#paths[@]} )); then
    tar -cpf "$backup/profiles.tar" -- "${paths[@]}"
    tar --compare -f "$backup/profiles.tar"
  fi
)
printf 'Retain this backup directory privately: %s\n' "$backup"
```

Check that the old commit can be checked out from the bundle or your original repository before switching. If backing up fails, leave the running version in place.

## Install or upgrade

When upgrading, first run `systemctl --user disable --now agent-desktop-reaper.timer` with the desktops stopped. This removes the previous timer target. The installer relinks the units and enables the new timer.

```bash
cd "$src"
./install.sh
export PATH="$HOME/.local/lib/owndesk/current/bin:$PATH"
test "$(readlink "$HOME/.local/lib/owndesk/current")" = "$(git rev-parse --short HEAD)"
systemctl --user is-active agent-desktop-reaper.timer
./install.sh --print-register
```

If installation fails, inspect the current selector before reopening any client. Re-enable the timer with the previous installer if needed. Keep the PATH addition in your shell configuration if desired. Existing registrations pointing through `current` can be reused after restarting clients. On first install review and run only the printed commands for your chosen client. Supply a distinct `T3CODE_THREAD_ID` per client. See [the usage guide](../README.md) and [agent instructions](../AGENTS.md).

## Smoke test without entering credentials

For fully synthetic testing use a fresh Linux account. New IDs can inherit saved OwnDesk login data. All sessions share one Unix account and filesystem. Private X11, D-Bus, clipboard and browser profiles provide routing separation for cooperative agents. Arbitrary code under the same UID can access the account's files.

```bash
id1="rc-$(cat /proc/sys/kernel/random/uuid)"
export AGENT_DESKTOP_ID="$id1"
agent-desktop start --wait 60
agent-desktop status
agent-desktop open --wait galculator
agent-desktop open --wait chrome about:blank
agent-desktop shot
agent-desktop handoff 'Local smoke check'
```

Open the printed loopback link privately on the same machine. Check the 1280×800 desktop, type a calculation, close and reconnect to the viewer. Closing it keeps the pause in force. Keep links and screenshots private. With the same ID in this shell, run the following after you finish.

```bash
agent-desktop handoff-active
agent-desktop release
agent-desktop stop
agent-desktop start
agent-desktop stop
agent-desktop list
unset AGENT_DESKTOP_ID
```

In a fresh registered thread check `log(windows())`, `log(launch("galculator"))`, `log(ui())` and `p = browser(); log(p.title())` through the single Python tool. Use a local blank page and disposable text. Check a second thread separately before adding real accounts. Do not run the disposable VM provisioning scripts on the laptop.

## Roll back or uninstall

Stop clients, desktops and handoffs as above. Disable the current reaper timer before switching. Return to the recorded previous code with its installer. Use the previous checkout directly if that revision is outside the bundle.

```bash
old=$(cat "$backup/previous")
git -C "$src" worktree add --detach "$backup/previous-source" "$old"
"$backup/previous-source/install.sh"
readlink "$HOME/.local/lib/owndesk/current"
systemctl --user is-active agent-desktop-reaper.timer
```

Switching the selected code preserves the profile directories. If you need the exact pre-upgrade data, stop everything again and preserve the newer directories separately. Extract the backup into an empty private staging directory and inspect it. Move whole directories back only to their original, now vacant locations. Avoid merging profiles or mixing Chrome versions. Keep the newer copy until the old installation has been checked. Sites may invalidate sessions independently.

To remove OwnDesk, keep the backup and source, stop the clients and all desktops, then run `"$src/install.sh" --uninstall`. It removes the managed releases, selector, user units and timer. It retains profiles, state and user configuration. Remove your own PATH change and the `pyautogui` registration through the client you configured. Reinstalling a previous release after uninstall requires its source checkout.

## Try an agent desktop with Openbox

XFCE is the default. Openbox is an experimental session for agents that do not need XFCE's panel, desktop icons, autostarts or shortcuts. See the [paired replay](../bench/paired/README.md) for speed and failure measurements. Keep XFCE installed for fallback. These instructions require the version containing `OWNDESK_SESSION`.

The session uses Ubuntu’s Openbox key bindings with one change. Alt+Tab and its reverse commit the switch on Tab, so a fast automated chord can release Alt without waiting for the switcher popup. Check the foreground window after switching.

Install the optional package and open a user service override.

```bash
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openbox
systemctl --user edit agent-desktop@.service
```

In the override, add the following setting under the service section.

```ini
[Service]
Environment=OWNDESK_SESSION=openbox
```

Save, run `systemctl --user daemon-reload` and start a new thread. Existing desktops keep their running window manager. In the new thread, `agent-desktop env` should include `DESKTOP_SESSION=openbox`. Remove only this setting and reload the user manager to restore XFCE for future starts. No change to host mode, display sharing, admission or idle timeout is required.

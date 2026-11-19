<h1 align="center">owndesk</h1>
<p align="center">Every AI agent gets its own Linux desktop.</p>
<p align="center"><img src="assets/demo.gif" alt="Two agents using private desktops"></p>

## Quick start

From a checkout on a fresh host with the requirements below, run these three lines in Bash.

```bash
./install.sh && export PATH="$HOME/.local/lib/owndesk/current/bin:$PATH"
systemctl --user link "$HOME"/.local/lib/owndesk/current/systemd/* && systemctl --user enable --now agent-desktop-reaper.timer
./install.sh --print-register
```

Review and run the printed commands for your client. Use the same `CLAUDE_CONFIG_DIR` as the client. Start two client sessions with distinct `T3CODE_THREAD_ID` values and call `log(windows())` in each. For manual CLI use, set `AGENT_DESKTOP_ID`. See [the agent guide](AGENTS.md).

## How it works

```text
thread → python tool → private Xvnc + XFCE desktop ← human via noVNC
```

Discovery allocates nothing. The first call starts a systemd user service with its own display, session bus, clipboard and Chrome profile. The reaper stops idle sessions after 30 minutes. Handoff pauses managed input and observation until release. For a remote viewer, forward the printed loopback port over SSH.

<p align="center"><img src="assets/comparison.svg" alt="Desktop comparison"></p>

**Trust model.** This is a trusted, same-Unix-user runtime without a security sandbox. Python can access the account's files, processes and network. Local users can connect to the unauthenticated loopback viewer ports. Use a trusted host.

## Requirements and configuration

Ubuntu 24.04 or compatible Linux, a systemd user manager with writable delegated cgroups, Chrome or Chromium, and the following packages (Ubuntu names).

```text
xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings xfce4-terminal thunar
tigervnc-standalone-server novnc websockify iproute2 dbus-x11 dconf-cli at-spi2-core
xauth xdotool wmctrl xclip x11-utils x11-xserver-utils scrot imagemagick ffmpeg
python3-dev python3-venv python3-pip python3-tk python3-gi gir1.2-gtk-3.0
gir1.2-atspi-2.0 libatk-adaptor libxkbcommon0 build-essential fuse3 ripgrep git
```

`--prefix DIR` selects the parent of the revision directories and the `current` link. Drain desktops before switching revisions and reconnect clients afterwards. The default cap is two. Set `T3OS_MAX_DESKTOPS=1..8` in `/etc/t3os/desktops.conf` or point `AGENT_DESKTOP_CONFIG` at a file with that assignment. A host with `/etc/t3os/mode` set to `work` uses `WORK_MAX_DESKTOPS` (default one).

Profiles live in `~/.local/share/agent-desktop`. Preview expiry with `agent-desktop prune --dry-run`. The timer removes profiles idle for `AGENT_DESKTOP_PROFILE_DAYS` (default 14) with no running unit or lease. Set the variable on the reaper service to change scheduled retention. Screenshots and recordings live under `~/.local/state/agent-desktop`.

Run `tests/run.sh` with `xvfb` installed for the fast protocol and CLI checks. On an idle installed host with two slots and a human viewer, run `tests/e2e.sh ~/.local/lib/owndesk/current`.

## Uninstall

Stop each desktop, run `systemctl --user disable --now agent-desktop-reaper.timer`, and remove the four owndesk unit links from `~/.config/systemd/user/`. Run `systemctl --user daemon-reload`, then `codex mcp remove pyautogui` or `claude mcp remove --scope user pyautogui` for each registered client. Remove the owndesk prefix. Profiles and evidence can be removed separately.

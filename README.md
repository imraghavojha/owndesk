<p align="center">
  <img src="assets/mascot.png" width="140" alt="The owndesk mascot, a smiling mint monitor with a cursor on its tail.">
</p>

<h1 align="center">owndesk</h1>

<p align="center">Every AI agent gets its own Linux desktop.</p>

<!-- Place the recorded demo at assets/demo.gif. -->
<p align="center"><img src="assets/demo.gif" width="720" alt="Demo of an agent using its private Linux desktop in owndesk."></p>

<p align="center"><img src="assets/comparison.svg" width="720" alt="Passes and median input tokens per run. owndesk passed 38/40 overall (28/30 on the six shared tasks), with 196,978 median input tokens. On those six tasks, screenshots only passed 26/30 with 210,971 tokens, stock Cua passed 19/30 with 2,102,825 tokens, and the custom Cua wrapper passed 3/30 with 393,141 tokens. Codex dropped screenshots for the custom wrapper."></p>

## Quick start

On a host with the packages below, replace `CLONE_URL` with this repository’s clone URL.

```bash
git clone CLONE_URL owndesk && cd owndesk
./install.sh
export PATH="$HOME/.local/lib/owndesk/current/bin:$PATH"
./install.sh --print-register
```

Review and run the printed commands for your client. Give each session a distinct `T3CODE_THREAD_ID`, or set `AGENT_DESKTOP_ID` for manual CLI use. [Agent guide](AGENTS.md)

## How it works

`thread → python tool → private TigerVNC + XFCE desktop ← human via noVNC`

Discovery allocates nothing. The first tool call starts a systemd user service with its own display, session bus, clipboard and Chrome profile. The reaper stops desktops after 30 minutes of inactivity. Handoff pauses managed input and observation until the human releases control.

**Why one python tool.** The tool batches actions and reads window, accessibility or browser text before requesting a screenshot. On six shared tasks it passed 28/30 trials, compared with 19/30 for stock Cua and 3/30 for the custom Cua wrapper. Across each configuration’s full run set, median input tokens were 196,978, 2,102,825 and 393,141 respectively. [Benchmark comparison](assets/comparison.svg)

**Trust model.** Python runs as the host user and can access that account’s files, processes and network. Local users can reach the unauthenticated loopback viewer ports. Use a trusted host and forward the viewer port over SSH for remote handoff.

## Configuration

Use Ubuntu 24.04 or compatible Linux with a systemd user manager, writable delegated cgroups, Chrome or Chromium, and these packages.

```text
xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar
tigervnc-standalone-server novnc websockify iproute2 dbus-daemon libglib2.0-bin dconf-cli at-spi2-core
xauth xdotool wmctrl xclip x11-utils x11-xserver-utils scrot imagemagick ffmpeg
python3-venv python3-pip python3-tk python3-gi gir1.2-gtk-3.0 gir1.2-atspi-2.0 libxkbcommon0
```

Pass `--prefix DIR` to select the release directory. Stop running desktops before upgrading and reconnect clients afterwards.
The cap is 1–8 desktops. The allocator reads `AGENT_DESKTOP_MAX` first, then `MAX_DESKTOPS=N` in `${AGENT_DESKTOP_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/agent-desktop/config}`, and defaults to 2.

Profiles live in `~/.local/share/agent-desktop`. The reaper prunes inactive profiles after seven days. Set `AGENT_DESKTOP_PROFILE_DAYS` on the reaper service to change retention. Preview expiry with `agent-desktop prune --dry-run`. Screenshots and recordings live in `~/.local/state/agent-desktop`.

## Uninstall

Stop each desktop and run `./install.sh --uninstall` with the original prefix. This disables the timer and unlinks the units. Remove the client registration with `codex mcp remove pyautogui` or `claude mcp remove --scope user pyautogui`. You can then remove the release directory. Profiles and recordings are kept separately.

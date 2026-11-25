<p align="center">
  <img src="assets/mascot.png" width="140" alt="The owndesk mascot, a smiling mint monitor with a cursor on its tail.">
</p>

<h1 align="center">owndesk</h1>

<p align="center">Every AI agent gets its own Linux desktop.</p>

<p align="center"><img src="assets/demo.gif" width="720" alt="Four agents working at once on one laptop, each on its own desktop: a Logisim circuit, a LibreOffice chart, a Wikipedia note in a text editor, and a web form. Played at 3.5x."></p>

<p align="center"><img src="assets/comparison.svg" width="720" alt="On six tasks, one python tool passed 29/30 runs at 183,506 median input tokens, the stock Cua driver 19/30 at 2,102,825, and a custom Cua wrapper 3/30. Some stock-driver screenshots went undelivered. On eight tasks, the newer owndesk release with text-first reads passed 38/40 runs in a median 61.0 s. The previous release passed 34/40 in 80.8 s."></p>

## Quick start

Use Ubuntu 24.04 or compatible Linux with a systemd user manager, writable delegated cgroups, Chrome or Chromium, and these packages.

```bash
sudo apt-get install -y \
  xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar \
  tigervnc-standalone-server novnc websockify iproute2 dbus-daemon libglib2.0-bin dconf-cli at-spi2-core \
  xauth xdotool wmctrl xclip x11-utils x11-xserver-utils scrot imagemagick ffmpeg \
  python3-venv python3-pip python3-tk python3-gi gir1.2-gtk-3.0 gir1.2-atspi-2.0 libxkbcommon0
```

Replace `CLONE_URL` with this repository’s clone URL.

```bash
git clone CLONE_URL owndesk && cd owndesk
./install.sh
export PATH="$HOME/.local/lib/owndesk/current/bin:$PATH"
./install.sh --print-register
```

Review and run the printed commands for your client. Add the PATH export to your shell profile to use `agent-desktop` in new shells. T3 supplies a unique `T3CODE_THREAD_ID` for each thread. [Agent guide](AGENTS.md)

For a standalone MCP client, give each session its own `T3CODE_THREAD_ID`. The worker joins the desktop service’s cgroup on its first call, so launch the client under your systemd user manager. From a login shell, start Codex in a user scope.

```bash
export T3CODE_THREAD_ID="$(cat /proc/sys/kernel/random/uuid)"
systemd-run --user --scope -- codex
```

You can substitute `claude` for `codex`. A shell already inside the user manager’s delegated cgroup can launch the client directly. Ask the client to run `log(windows())` with the `python` tool. The same shell can run lifecycle commands with the exported ID. For CLI-only sessions, set a unique `AGENT_DESKTOP_ID` instead. This variable takes precedence for CLI commands.

## How it works

`thread → python tool → private TigerVNC + XFCE desktop ← human via noVNC`

Discovery allocates nothing. The first tool call starts a systemd user service with its own display, session bus, clipboard and Chrome profile. The reaper stops desktops after 30 minutes of inactivity. A recording on its own can reach that idle limit.

Handoff pauses managed input and observation. `agent-desktop handoff --view-only` prints a noVNC URL with the View Only preference enabled. The viewer can turn it off and the server accepts input. Closing the viewer tab leaves the handoff pending and exempts the desktop from idle cleanup. Run `agent-desktop release` with the same desktop ID to return control.

**Benchmark.** On six shared tasks, owndesk’s single `python` tool passed 29/30 runs at 184k median input tokens. The stock Cua driver in code mode passed 19/30 at 2.1M, with screenshot-delivery failures in some runs. On eight shared tasks, the newer owndesk release with text-first reads passed 38/40 runs in a median 61.0 s. The previous release passed 34/40 in 80.8 s. [Benchmark](assets/comparison.svg)

**Trust model.** Python runs as the host user and can access that account’s files, processes and network. Local users can reach the unauthenticated loopback viewer ports. Use a trusted host and forward the viewer port over SSH for remote handoff.

## Configuration

Pass `--prefix DIR` to select the release directory. Stop running desktops before upgrading and reconnect clients afterwards.
The cap is 1–8 desktops. The allocator reads `AGENT_DESKTOP_MAX` first, then `MAX_DESKTOPS=N` in `${AGENT_DESKTOP_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/agent-desktop/config}`, and defaults to 2.

Profiles live in `~/.local/share/agent-desktop`. The reaper prunes inactive profiles after seven days. Set `AGENT_DESKTOP_PROFILE_DAYS` on the reaper service to change retention. Preview expiry with `agent-desktop prune --dry-run`. Screenshots and recordings live in `~/.local/state/agent-desktop`.

## Uninstall

Stop each desktop and run `./install.sh --uninstall` with the original prefix. This disables the timer and unlinks the units. Remove the client registration with `codex mcp remove pyautogui` or `claude mcp remove --scope user pyautogui`. You can then remove the release directory. Profiles and recordings are kept separately.

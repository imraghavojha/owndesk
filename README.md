<p align="center">
  <img src="assets/mascot.png" width="140" alt="The owndesk mascot, a smiling mint monitor with a cursor on its tail.">
</p>

<h1 align="center">owndesk</h1>

<p align="center">Every AI agent gets its own Linux desktop.</p>

<p align="center"><img src="assets/demo.gif" width="720" alt="Four agents working at the same time on one laptop, each on its own desktop with its own plushie cursor: a Logisim circuit, a LibreOffice chart, a Wikipedia note in a text editor, and a web form. Played at 2x."><br><sub>Cursors by <a href="https://prathje.github.io/plushies/">plushies</a></sub></p>

Each agent thread gets a private desktop and one MCP tool, `python`. The agent sends code, and the variables persist between calls:

```python
log(launch("galculator"))   # any installed app; 0x01600003 "Galculator" "galculator" 316x329+482+263 [focused]
pyautogui.write("12*34\n")
log(ui())                   # the app's controls as text, including the display: 408
page = browser()            # Playwright page in this desktop's own Chrome
page.goto("https://example.com"); log(page.title())
```

It reads text first and sends a screenshot only when asked, with `view()`. A human can take over any desktop in a browser.

<p align="center"><img src="assets/comparison.svg" width="720" alt="On six tasks, one python tool passed 29/30 runs at 183,506 median input tokens, the stock Cua driver 19/30 at 2,102,825, and a custom Cua wrapper 3/30. On eight tasks, text-first reads passed 38/40 runs in a median 61.0 s, against 34/40 in 80.8 s for the screenshot-only release."></p>

[Benchmark details](docs/benchmark.md)

## Install

Ubuntu 24.04 with a systemd user session. Install [Google Chrome](https://www.google.com/chrome/) from its `.deb`. Ubuntu's Chromium is a snap and cannot use owndesk's private profiles.

```bash
sudo apt-get install -y \
  xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar \
  tigervnc-standalone-server novnc websockify iproute2 dbus-daemon libglib2.0-bin dconf-cli at-spi2-core \
  xauth xdotool wmctrl xclip x11-utils x11-xserver-utils scrot imagemagick ffmpeg \
  python3-venv python3-pip python3-tk python3-gi gir1.2-gtk-3.0 gir1.2-atspi-2.0 libxkbcommon0
git clone https://github.com/imraghavojha/owndesk.git && cd owndesk
./install.sh
export PATH="$HOME/.local/lib/owndesk/current/bin:$PATH"
./install.sh --print-register
```

For Codex, run both printed commands, `codex mcp add` and `python3 …/lib/register.py codex`. The second forwards the thread ID. For Claude, run the printed `claude mcp add` command. Give agents [AGENTS.md](AGENTS.md) as instructions.

T3 Code gives every thread its own `T3CODE_THREAD_ID`. With another client, set a unique one per session and start the client inside your user manager:

```bash
T3CODE_THREAD_ID="$(cat /proc/sys/kernel/random/uuid)" systemd-run --user --scope -- codex
```

## How it works

```text
agent thread → python tool → its own TigerVNC + XFCE desktop ← human in noVNC
```

The first tool call starts a systemd user service with its own display, session bus, clipboard and Chrome profile. Every five minutes the reaper stops desktops idle for 30 minutes and deletes profiles unused for seven days. `agent-desktop handoff` gives a human a noVNC link and pauses the agent. From another terminal, `agent-desktop handoffs` lists them, and `AGENT_DESKTOP_ID=<id> agent-desktop release` returns control.

The design follows OpenAI's [code-execution recipe](https://developers.openai.com/api/docs/guides/tools-computer-use-integration#expose-a-code-execution-tool) for computer use and the [OSWorld](https://github.com/xlang-ai/OSWorld) PyAutoGUI action space.

**Trust model.** Agents run as your user and can reach your files, processes and network. This is isolation between agents, not a sandbox. Viewer ports listen on loopback without a password, so forward them over SSH for remote takeover.

## Configuration

| Setting | Default |
|---|---|
| `MAX_DESKTOPS=N` in `~/.config/agent-desktop/config`, or `AGENT_DESKTOP_MAX` | 2, up to 8 |
| `AGENT_DESKTOP_PROFILE_DAYS` on the reaper service | 7 |
| `./install.sh --prefix DIR` | `~/.local/lib/owndesk` |

A 2-core, 8 GB laptop runs four desktops. Memory stays comfortable, and CPU is the limit when several apps start at once. Profiles live in `~/.local/share/agent-desktop`, and screenshots and recordings in `~/.local/state/agent-desktop`. `agent-desktop --help` lists the CLI.

## Uninstall

Stop running desktops, then run `./install.sh --uninstall` with the same prefix you used to install. This disables the reaper timer and removes the unit links, `current`, and installed releases. Profiles and recordings stay until you delete them. Remove the client registration with `codex mcp remove pyautogui` or `claude mcp remove --scope user pyautogui`.

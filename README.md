<p align="center">
  <img src="assets/mascot.png" width="140" alt="The owndesk mascot, a smiling mint monitor with a cursor on its tail.">
</p>

<h1 align="center">owndesk</h1>

<p align="center">Every AI agent gets its own Linux desktop.<br>Made for personal use on one old laptop.</p>

<p align="center"><img src="assets/demo.gif" width="720" alt="Four agents on one laptop, each on its own desktop with its own plushie cursor: a Logisim circuit, a LibreOffice chart, a Wikipedia note in a text editor, and a web form. Played at 2x."><br><sub>Cursors by <a href="https://prathje.github.io/plushies/">plushies</a></sub></p>

Each thread gets one MCP tool, `python`. It reads apps and pages as text and takes a screenshot only when asked. Variables persist between calls:

```python
log(launch("galculator"))   # any installed app
pyautogui.write("12", interval=0.15)
pyautogui.press("*")
pyautogui.write("34", interval=0.15)
pyautogui.press("enter")
log(ui())                   # the app's controls as text
page = browser()            # Playwright page in this desktop's Chrome
view()                      # a screenshot, when text is not enough
```

```text
agent thread → python tool → its own TigerVNC + XFCE desktop ← you, in a browser tab
```

## Install

For **0.1.0-rc.3** use the [manual XPS guide](docs/xps.md) to verify the source bundle, back up stopped profiles, install or roll back. Read the [maintainability review](docs/maintainability.md) for the supervisor and compatibility tradeoffs. The generic clone below follows the default branch. Use the pinned bundle for the candidate.

Ubuntu 24.04 with a systemd user session, and Google Chrome from its `.deb`.

```sh
sudo apt-get install -y \
  xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar \
  tigervnc-standalone-server novnc websockify iproute2 dbus-daemon libglib2.0-bin dconf-cli at-spi2-core \
  git cargo rustc xauth xdotool wmctrl xclip x11-utils x11-xserver-utils scrot imagemagick ffmpeg galculator \
  python3-venv python3-pip libatomic1 python3-tk python3-gi gir1.2-gtk-3.0 python3-dbus
git clone https://github.com/imraghavojha/owndesk.git && cd owndesk
./install.sh
export PATH="$HOME/.local/lib/owndesk/current/bin:$PATH"   # add to ~/.bashrc to keep it
./install.sh --print-register
```

The installer compiles a small Rust stdio supervisor from the locked Cargo dependencies. Only the Python worker executes tool calls.

Run the printed commands for Codex or Claude, or add the printed setting for OpenCode, and give agents the short [AGENTS.md](AGENTS.md). Start OpenCode with `owndesk-opencode`, or set its full path as the OpenCode binary in T3 Code. It gives each OpenCode process its own desktop, so a thread whose OpenCode restarts also starts on a fresh desktop. T3 Code sets `T3CODE_THREAD_ID` per thread. Outside T3 Code, start each client session in a user scope with a fresh thread ID:

```sh
T3CODE_THREAD_ID="$(cat /proc/sys/kernel/random/uuid)" systemd-run --user --scope -- codex
```

## Use

- **Sign in once:** `agent-desktop login` prints a link to a desktop. Sign in to your sites there, then run `AGENT_DESKTOP_ID=owndesk-login agent-desktop release` in another terminal. Once login prints `Saved.`, new desktops start with those sign-ins.
- **Take over:** ask the agent to run `agent-desktop handoff` and send you the link to its screen. Tell it when you are done and it runs `agent-desktop release`.
- **Slots:** 2 desktops at a time, up to 8 with `MAX_DESKTOPS=N` in `~/.config/agent-desktop/config`. A desktop stops after 30 idle minutes, or sooner if its agent has gone and another needs the slot.
- **Stuck code:** a call is stopped after 100 seconds. The desktop and its apps stay up.
- **Downloads:** each desktop saves to its own folder in `~/Downloads/owndesk`. They stay after it stops. Its temporary files do not.
- **Kept apart, not a sandbox:** on Linux 6.12 or newer, code in the `python` tool cannot kill another desktop's apps. `sudo` works there as usual. Agents still run as your user, share your files and can do anything from their own shell.

`agent-desktop --help` lists the rest. `./install.sh --uninstall` removes the install and keeps your profiles.

## Verification

See the [disposable Ubuntu test guide](docs/verification.md) for installed checks, synthetic sign-ins, fault replay and GUI task grading. The [first-round results](docs/results.md) and [experiment log](docs/experiments.md) cover earlier desktop resource use and latency. The [candidate review record](https://github.com/imraghavojha/owndesk/blob/cloud/owndesk-release-candidate/docs/round2.md) accompanies the tested source after verification.

## Compare models

[bench](bench/README.md) runs three short tasks with pass or fail grading.

## Why one Python tool

These historical model trials predate the release candidate.

| Design | Passes of 30 | Median input tokens per run |
|---|---:|---:|
| One `python` tool | 27 | 197k |
| Two tools, one action per call | 27 | 604k |
| Microsoft HCU | 22 | 495k |
| Stock Cua Driver † | 19 | 2.10M |
| Custom Cua wrapper † | 4 | 261k |

Six desktop tasks, 5 runs each, GPT-6 Luna Medium. † Many of their screenshots never reached the model. [Process and decision](docs/benchmark.md)

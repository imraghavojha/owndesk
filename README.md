<p align="center">
  <img src="assets/mascot.png" width="140" alt="The owndesk mascot, a smiling mint monitor with a cursor on its tail.">
</p>

<h1 align="center">owndesk</h1>

<p align="center">A Linux workspace for AI agents. Run checks in a shell and start a private desktop when you need one.</p>

## Run independent checks

Use the regular shell for coding and data work. Group related reads and searches into one call. For independent checks, run this from the checkout with Bash 5.1+ and GNU coreutils. No installation or service is required.

```sh
bin/agent-check -j 2 'bash -n bin/agent-check' 'tests/agent-check.sh'
```

Each argument runs in a fresh Bash with `-e` and `pipefail`. Checks report their number in completion order. A failed check prints its exit status and the last 4 KiB of output. The group exits nonzero if any failed. Use this for independent checks whose exit status decides success. Run commands directly when you need their full output or stdin. The default concurrency is `nproc`. Use `-j 1` for heavy builds on a shared machine.

Before a large build, run `bin/agent-capacity` on Linux. It uses awk and GNU coreutils to show CPU quota, host pressure and free space on the current filesystem. It checks each visible cgroup v2 ancestor and shows the usage closest to each memory limit. Parent limits include sibling jobs. Usage includes cache, so the gap to a limit is not a prediction of how much RAM you can allocate. Check other volumes separately with `df -h` if caches or worktrees live elsewhere.

For several agents working on one repository, see [parallel worktrees](bench/agents/README.md#parallel-worktrees) for checkout costs and an optional way to reuse installed packages.

For repeated Python analysis, the [experimental workspace server](bench/agents/README.md#experimental-workspace-server) keeps imports and variables between calls. Per-call approvals can outweigh the time it saves.

## Use the tools from another project

From this checkout, run `export PATH="$PWD/bin:$PATH"` before starting the agent. Or download the `owndesk-headless` artifact from a successful [CI run](https://github.com/imraghavojha/owndesk/actions/workflows/ci.yml). Unzip it in an empty directory and run

```sh
sha256sum -c owndesk-headless.tar.gz.sha256
tar -xzf owndesk-headless.tar.gz
export PATH="$PWD/owndesk/bin:$PATH"
agent-capacity
```

The archive contains the three executables, the license and the [shell instructions](AGENTS.md#shell-and-code) in `owndesk/shell.md`. Copy the instructions into your project’s agent notes to make the tools discoverable.

## Start a coding VM

For a fresh Ubuntu cloud image, run `tools/cloud-init.sh > owndesk.yaml` on your workstation. You can also use `owndesk-headless.yaml` from the CI artifact after checking its SHA-256 sum. Review the file and supply it as cloud-init user data when you create the VM. Set up SSH access through your provider as usual.

First boot installs the three tools in `/usr/local/bin`, plus Git, the C/C++ build tools, Python virtual environments, ripgrep, SQLite and a few shell utilities. It needs access to the Ubuntu package mirrors. Bring your own agent client and project-specific runtimes. The profile leaves login settings alone and starts no OwnDesk service.

After connecting, run

```sh
cloud-init status --wait
agent-capacity
agent-check 'git --version' 'python -c "import sqlite3"'
cat /usr/local/share/owndesk/shell.md
```

## Use a private desktop

<p align="center"><img src="assets/demo.gif" width="720" alt="Four agents on one laptop, each on its own desktop with its own plushie cursor: a Logisim circuit, a LibreOffice chart, a Wikipedia note in a text editor, and a web form. Played at 2x."><br><sub>Cursors by <a href="https://prathje.github.io/plushies/">plushies</a></sub></p>

Each thread gets one MCP tool, `python`. It reads apps and pages as text and takes a screenshot only when asked. Variables persist between calls:

```python
log(launch("mousepad"))     # replace with any installed editor
log(windows())              # check which window has focus
log(ui())                   # inspect the controls before typing

# In the next call, once the blank document has focus
type_text("Follow up on the delivery by noon.")
key("ctrl", "s")
log(ui())                   # inspect the save dialog
view()                      # a screenshot, when text is not enough
display(screenshot(region=(20, 40, 240, 80)))  # left, top, width, height

page = browser()            # Playwright page in this desktop's Chrome
```

```text
agent thread → python tool → private desktop → verified app or file result
```

For keyboard work, use `type_text("example")` and `key("ctrl", "s")`. Check focus before typing and verify the saved result. Use `drag(x1, y1, x2, y2)` to drop an item, and check where it landed. Use `pyautogui` for clicks and custom timing. Openbox uses a shorter pause and keeps extra time for clipboard transfers. If the first shortcut or browser text entry after launch reports a focus change, inspect the new window before trying again.

Reuse the same page and desktop for related work. See [cold and repeat timings](docs/desktop-manager.md#two-ways-to-avoid-paying-startup-costs-repeatedly). Use `browser()` for the regular Chrome profile. For a disposable task, `browser(temporary=True)` or `launch("chrome-temp", url, wait=0)` starts a separate blank profile in the desktop runtime directory. It skips saved sign-ins, persists across calls on that desktop, and disappears when the desktop stops. Downloaded files remain in the desktop’s downloads folder. See the [storage limits](docs/operations.md#temporary-browser-profiles).

## Install on an existing host

Start with the [installation and recovery guide](docs/operations.md) for Ubuntu 24.04, systemd user sessions and cgroup v2. Use a full checkout at a trusted commit. Run as the desktop owner.

```sh
./install.sh --dry-run --client none
./install.sh --client none
export PATH="$HOME/.local/lib/owndesk/current/bin:$PATH"
./install.sh --verify
agent-desktop doctor
agent-desktop smoke --json
./install.sh --print-register --client codex
```

Choose Codex, Claude or OpenCode and apply only the corresponding registration. Give agents the short [AGENTS.md](AGENTS.md). From plain SSH, use `agent-desktop scope --new --cwd "$PWD" -- codex`. The registered `agent-desktop mcp` command also handles launch from outside the delegated cgroup.

## Operate unattended

```sh
agent-desktop monitor --json
agent-desktop monitor --ssh my-existing-alias --watch 10
agent-desktop doctor --report
agent-desktop gc --days 7
```

Monitor and doctor leave leases alone. Smoke creates a disposable, unseeded desktop. Release cleanup defaults to a preview. See [operations](docs/operations.md) for client identity, shell attachment, capacity, network checks, explicit cleanup and rollback. The [XPS instructions](docs/xps.md) describe the earlier release candidate.

## Use

- **Optional sign-in** lets new desktops start with saved sessions. `agent-desktop login` prints a link. Sign in there, then run `AGENT_DESKTOP_ID=owndesk-login agent-desktop release` in another terminal. Wait for `Saved.`.
- **Take over:** ask the agent to run `agent-desktop handoff` and send you the link to its screen. Tell it when you are done and it runs `agent-desktop release`.
- **Slots:** 2 desktops at a time, up to 8 with `MAX_DESKTOPS=N` in `~/.config/agent-desktop/config`. A desktop stops after 30 idle minutes, or sooner if its agent has gone and another needs the slot.
- **Stuck code:** a call is stopped after 100 seconds. The desktop and its apps stay up.
- **Downloads:** each desktop saves to its own folder in `~/Downloads/owndesk`. They stay after it stops. Its temporary files do not.
- **Kept apart, not a sandbox:** on Linux 6.12 or newer, code in the `python` tool cannot kill another desktop's apps. `sudo` works there as usual. Agents still run as your user, share your files and can do anything from their own shell.

`agent-desktop --help` lists the rest. `./install.sh --uninstall` removes managed links and eligible releases, keeping profiles and protected releases.

## Verification

[Replay agent workloads](bench/agents/README.md) with one, two or four real Codex clients. Measure shell commands, code edits, tests and data analysis with a fixed local request sequence.

See the [disposable Ubuntu test guide](docs/verification.md) for installed checks, synthetic sign-ins, fault replay and GUI task grading. The [first-round results](docs/results.md) and [experiment log](docs/experiments.md) cover earlier desktop resource use and latency. The [candidate review record](https://github.com/imraghavojha/owndesk/blob/cloud/owndesk-release-candidate/docs/round2.md) accompanies the tested source after verification.

See [measured XPS and T3OS results](docs/desktop-manager.md), [manager operations](docs/operations.md#openbox-manager), the [feature comparison](docs/t3os-comparison.md) and [Openbox instructions](docs/xps.md#try-an-agent-desktop-with-openbox) for the experimental lightweight session.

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

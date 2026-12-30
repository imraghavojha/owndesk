<p align="center">
  <img src="assets/mascot.png" width="140" alt="The owndesk mascot, a smiling mint monitor with a cursor on its tail.">
</p>

<h1 align="center">owndesk</h1>

<p align="center">Run coding agents side by side on Linux. Give each its own files and check their changes together.</p>

## Start from an active project

Use Linux with Bash, Git, GNU coreutils and `flock`. From the OwnDesk checkout, put the tools on your path. Switch to your project and choose the directories needed for the task.

```sh
export PATH="$PWD/bin:$PATH"
cd ~/projects/app
owndesk --worktree ../fix src tests
cd ../fix
codex
```

This creates a [sparse Git worktree](docs/agents.md#parallel-worktrees) at the current commit. Local edits stay in your original checkout. Use a new directory for each agent and `cd` back into it to resume. For a full checkout use `git worktree add --detach ../fix HEAD`.

If the agent needs your **uncommitted edits**, [start from a snapshot](docs/agents.md#start-from-unfinished-edits) with `owndesk --snapshot ../fix pyproject.toml src tests` instead of the worktree command. The agent can hand back just its own changes.

A sandboxed agent can [test and export named files](docs/agents.md#hand-off-a-change) without writing to the Git index. For a Python project that imports from `src`, run this in the worktree after editing `src/api.py`.

```sh
agent-check --files src/api.py -- -v 'PYTHONPATH=src python -m pytest -q tests/test_api.py' > api.patch
```

The check applies the patch to a clean checkout and verifies its Git tree before testing. `-v` shows the end of the test log on stderr. Only the patch goes to `api.patch`. If the test only needs specific directories, [limit the checkout](docs/agents.md#check-a-small-part-of-a-large-repository) with `--scope`. Review patches before applying them. For multiple workers, [check the combined patch](docs/agents.md#check-several-agents-together) once with `agent-check --combine`.

## Reuse installed dependencies

For a project that works at a different path, prepare a dedicated standalone clone once. Each agent can copy it with its installed dependencies, build outputs and Git directory. Create virtual environments or absolute-path caches inside the new checkout.

```sh
cd ~/projects/prepared
owndesk --copy ../fix codex
```

From another terminal in the same repo, run `owndesk --copy ../review claude` for a separate agent. Replace the agent with any command. Once it exits, resume using the same directory.

```sh
owndesk --copy ../fix git status --short
owndesk --copy ../fix git diff --cached --binary "$(git rev-parse HEAD)"
```

The diff shows staged and committed work together. To [verify the patch](docs/agents.md#hand-off-a-change) without unstaged or untracked files, use `agent-check --patch`. The checkout is also available directly at `../fix/repo`.

Copies use filesystem reflinks where available. Otherwise budget space for the entire clone per worker. For builds that need the original path, use a [writable view](docs/agents.md#work-from-a-prepared-clone). Use either workflow only for trusted code. Keep the source unchanged and the client's sandbox enabled.

For repeated verification, [apply each patch to a fresh copy of a prepared build](docs/agents.md#test-a-patch-against-a-prepared-build). You can use the same approach in a [Linux container](tools/Containerfile) without installing the build tools on the host.

## Run independent checks

Use the regular shell for coding and data work. Group related reads and searches into one call. For independent checks, run this from the checkout on Linux with Bash 5.1+, awk and coreutils. No installation or service is required.

```sh
bin/agent-check 'bash -n bin/agent-check' 'tests/agent-check.sh'
```

Each argument runs in a fresh Bash with `-e` and `pipefail`. Checks report their number in completion order. Add `-v` for the last 4 KiB from each successful check. A failed check prints its exit status and the last 4 KiB of output. For longer failures it also prints the path to a [private log](docs/agents.md#investigate-a-failed-check). The group exits nonzero if any failed. Use this for independent checks whose exit status decides success. Use the shell directly for full output or stdin. By default, `agent-check` uses `nproc` capped at the visible CPU quota rounded up. Run `bin/agent-capacity jobs` to see the worker count. Use `-j 1` for heavy builds on a shared machine.

During iteration, run a focused test first. For independent checks, put likely failures first and use `-x` to stop launching more checks after a failure. Checks already running finish and report their results. All checks must pass to produce a patch. Omit `-x` to see every failure.

```sh
agent-check -x -j 2 'make lint' 'make unit' 'make integration' 'make docs'
```

Before a large build, run `bin/agent-capacity` on Linux. It shows CPU quota, host pressure and free space on the current filesystem. It checks each visible cgroup v2 ancestor and shows the usage closest to each memory limit. Parent limits include sibling jobs. Usage includes cache, so the gap to a limit is not a prediction of how much RAM you can allocate. Check other volumes separately with `df -h` if caches or worktrees live elsewhere.

For long builds in a systemd login session, [run a named job](docs/agents.md#keep-a-job-running-after-ssh-logout) with `bin/owndesk-job start build -- make`. Check the result with `bin/owndesk-job status build --wait 60`.

For several agents working on one repository, see [parallel worktrees](docs/agents.md#parallel-worktrees) for checkout costs and an optional way to reuse installed packages.

For repeated Python analysis, the [experimental workspace server in this checkout](bench/agents/README.md#experimental-workspace-server) keeps imports and variables between calls. Per-call approvals can outweigh the time it saves.

## Use the tools from another project

From this checkout, run `export PATH="$PWD/bin:$PATH"` before starting the agent. Or download the `owndesk-headless` artifact from a successful [CI run](https://github.com/imraghavojha/owndesk/actions/workflows/ci.yml). Unzip it in an empty directory where you want to keep the tools and run

```sh
sha256sum -c owndesk-headless.tar.gz.sha256
tar -xzf owndesk-headless.tar.gz
```

For Codex, you can use the archive as a [skill](SKILL.md) without changing your path or project instructions. From the same directory, run

```sh
mkdir -p "$HOME/.agents/skills"
ln -sT "$PWD/owndesk" "$HOME/.agents/skills/verify-git-patch"
```

In your project, ask Codex to `Use $verify-git-patch to test my changes on a clean checkout and save the patch.`

To use the tools directly or with other clients, run these commands after extraction. The archive includes [shell instructions](AGENTS.md#shell-and-code) in `owndesk/shell.md`.

```sh
export PATH="$PWD/owndesk/bin:$PATH"
agent-capacity
```

## Start a coding VM

Start with a fresh Ubuntu 24.04 or 26.04 cloud image. [Ubuntu Minimal](https://cloud-images.ubuntu.com/minimal/releases/) used less disk in [matched boot tests](https://github.com/imraghavojha/owndesk/actions/runs/52580375531) and can take longer to provision. Run `tools/cloud-init.sh > owndesk.yaml` on your workstation. You can also use `owndesk-headless.yaml` from the CI artifact after checking its SHA-256 sum. Review the file and supply it as cloud-init user data when you create the VM. Set up SSH access through your provider as usual.

On a provider with a user data limit such as [EC2’s 16 KiB](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html), use the artifact’s `owndesk-headless.yaml.gz` or run `gzip -9n -c owndesk.yaml > owndesk.yaml.gz`. Upload the compressed file through an interface that accepts binary data. [Cloud-init unpacks it](https://docs.cloud-init.io/en/latest/explanation/format/gzip.html) before reading the configuration.

On Linux with KVM, [check the host requirements](docs/agents.md#give-each-agent-a-linux-vm), then run

```sh
tools/ubuntu.sh 26.04 ../ubuntu
tools/worker.sh ../ubuntu/base.qcow2 ../worker 2222
../worker/start
```

Each VM gets its own system and SSH keys. [Named jobs](docs/agents.md#keep-a-job-running-after-ssh-logout) keep running when SSH disconnects. A shared read-only project disk lets workers reuse prepared builds at the original path, including virtual environments. For repeated launches, [prepare the packages once](docs/agents.md#prepare-a-base-for-repeated-vm-launches). The optional build script can include Codex or a client of your choice.

First boot installs the tools in `/usr/local/bin`, plus Git, C/C++ build tools, ripgrep, SQLite and Python with virtual environments, Requests, Beautiful Soup and Pillow. A fresh image needs access to the Ubuntu package mirrors. Install missing tools and clients as the login user. The profile targets a dedicated development VM. It starts no OwnDesk service. The [T3 OS installer option](docs/agents.md#build-on-the-full-t3-os-installer) is available separately.

The VM uses [T3 OS’s file limits](https://github.com/imraghavojha/owndesk/blob/0a44ffcd6940ff9bd0b4587be8efce660258e34b/boot/parity.md#file-watching-in-parallel-worktrees). Each user gets 524,288 file watches and 1,024 inotify instances. New user logins and systemd user services get open-file limits of 65,536 soft and 1,048,576 hard. This let 12 simultaneous T3 Code worktrees watch edits on both Ubuntu releases. Three worked with the original limits.

The VM includes Bubblewrap for sandboxed commands. On images that restrict user namespaces and lack the Bubblewrap profile, it installs and loads [Ubuntu’s AppArmor profile](https://developers.openai.com/codex/concepts/sandboxing#prerequisites). The system-wide restriction stays in place.

After connecting, run

```sh
cloud-init status --wait
agent-capacity
agent-check 'git --version' 'python -c "import sqlite3"'
python -c 'import bs4, requests, PIL'
```

The [Codex image example](tools/codex.sh) includes the client and shell instructions. Sign in separately on each worker. Keep credentials out of the shared image and cloud-init.

For a manual setup, use the [CLI installer](https://developers.openai.com/codex/cli) as your login user. To load the [shell instructions](AGENTS.md#shell-and-code) across projects on a fresh account, run

```sh
mkdir -p "${CODEX_HOME:-$HOME/.codex}"
ln -sT /usr/local/share/owndesk/shell.md "${CODEX_HOME:-$HOME/.codex}/AGENTS.md"
```

The link leaves any existing file in place. If you already have instructions, copy in the relevant lines. [Codex reads an override first](https://developers.openai.com/codex/guides/agents-md). For unattended work, see [jobs that survive SSH logout](docs/agents.md#keep-a-job-running-after-ssh-logout).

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

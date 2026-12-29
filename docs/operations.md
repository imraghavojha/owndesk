# Unattended OwnDesk

## Prepare an existing host

Use an unprivileged, dedicated Linux account with systemd 254+, a user session and cgroup v2 memory accounting. Ubuntu 24.04 is the tested target. Desktops share the account's files and privileges. Separate mutually untrusted jobs by account or VM.

Start with a full Git checkout at a reviewed commit. Run `./install.sh --dry-run --client none` from a normal login. A failed prerequisite blocks installation. Have the host administrator supply missing packages. On Ubuntu the base list is

```sh
sudo apt-get update
sudo apt-get install --no-install-recommends \
  git build-essential cargo rustc python3-venv python3-pip libatomic1 libxres1 python3-tk python3-gi python3-dbus \
  dbus-user-session dbus-daemon dbus-bin libglib2.0-bin dconf-cli at-spi2-core gir1.2-gtk-3.0 gir1.2-atspi-2.0 \
  xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings thunar tigervnc-standalone-server \
  xauth xdotool wmctrl xclip x11-utils x11-xserver-utils scrot imagemagick iproute2 openssh-client
```

For a smaller installation on a fresh host, replace the six packages from `xfce4-session` through `thunar` with `openbox`. OwnDesk selects Openbox when `xfce4-session` is absent. If both are installed, XFCE remains the default. See the [Openbox differences and override](xps.md#try-an-agent-desktop-with-openbox).

Add Google Chrome Stable for browser jobs, `ffmpeg` for recording, or `novnc` and `websockify` for optional handoff. For jobs that must survive logout, check `loginctl show-user "$USER" -p Linger` and arrange lingering with the administrator.

## Install and select clients

```sh
git rev-parse HEAD
./install.sh --dry-run --client none
./install.sh --client none
prefix=$HOME/.local/lib/owndesk
export PATH="$prefix/current/bin:$PATH"
./install.sh --verify
agent-desktop doctor
agent-desktop smoke --json
./install.sh --print-register --client codex
```

The installer archives committed HEAD. It starts the Playwright driver without opening a browser to check its shared libraries. For pre-manifest installs, doctor warns about missing integrity evidence and skips Python imports. Use `./install.sh --verify` in a full checkout to compare legacy sources with Git. The first build needs Cargo and pip access or populated caches. Repeat installation verifies and reuses the same release. Use the same `--prefix DIR` on every operation for a custom install. Reserve `--no-link` for separate unlinked code trees.

When the system Node in `/usr/local/bin` or `/usr/bin` is version 22 or newer, the installer uses it with Playwright’s source distribution. This avoids about 117 MB per release. Keep that system package installed while using those releases. Other installations use Playwright’s bundled Node with debugging symbols removed. The driver keeps compiled code under `~/.cache/owndesk/playwright` unless you set `NODE_COMPILE_CACHE`.

Client configuration stays untouched. Repeat `--client codex`, `--client claude` or `--client opencode` during installation to check executables and print their instructions. Review and apply the selected registration once. OpenCode uses `owndesk-opencode`. Existing direct registrations can still run inside the user manager.

## Launch from plain SSH

```sh
cd /path/to/project
agent-desktop scope --new --cwd "$PWD" -- codex

# In the client shell with its own T3CODE_THREAD_ID
agent-desktop start --wait 900
agent-desktop shell --cwd "$PWD" -- bash -c 'pwd; xdpyinfo >/dev/null'
```

Use a fresh ID per independent client. Both `scope` and the registered `agent-desktop mcp` detect processes outside `user@UID.service`. A bare `systemd-run --user --scope` may fail to move an SSH child across the delegation boundary. OwnDesk starts a transient service inside the manager with literal arguments, the project directory and connected stdio. It forwards PATH and the selected ID. Other variables come from the manager. Keep credentials out of arguments.

T3 Code supplies `T3CODE_THREAD_ID`. For nested commands select the inner ID with `--agent codex` (`CODEX_THREAD_ID`), `--agent claude` (`CLAUDE_CODE_SESSION_ID`) or `--agent t3`. Use `--id ID` only for a known session. `shell` checks the live lease, private display, bus and pending handoff. Retry stale attachments from a clean parent. Shell commands keep the caller's cgroup. Use `open` or MCP `launch()` for GUI apps in the desktop cgroup.

## Observe without renewing leases

```sh
agent-desktop doctor --json
agent-desktop doctor --report
agent-desktop monitor --watch 10 --json
agent-desktop monitor --ssh my-existing-alias --json
agent-desktop network --dns my-host.example --ssh my-existing-alias --attempts 3 --timeout 5
agent-desktop network --tailscale
```

| Command | What to expect |
|---|---|
| `doctor` | Stable check IDs with fixes. Exit 1 on required failures, 0 for warnings alone. Share `--report` for JSON without host-specific details. |
| `monitor` | Anonymous snapshot of live waiters, occupied slots, readiness, lease ages, resources and failed units. Missing readings are null. Row numbers apply to one snapshot. `ok` indicates a successful observation. |
| `monitor --ssh` | Existing trusted OpenSSH alias, batch authentication, strict host keys, forwarding and key updates disabled. Requires the default remote install and matching schema. |
| `network` | Local routes by default. Opt in to system name resolution, SSH `true` or local Tailscale status. Use 1–4 attempts and 1–15 seconds per subprocess. Transient retries wait 0.25, 0.5 and 1 second. |

`--watch` repeats until interrupted. A failed single observation exits 1. Recent failures use structured results only, up to ten from the last 100 matching user-service failure records within an hour, filtered to OwnDesk. Keep raw logs, profiles, screenshots, URLs and identifiers private.

**Smoke starts a desktop.** It reserves a synthetic ID and empty browser profile, exercises MCP and stops only that session. It never evicts another desktop or copies the login profile. A cleanup failure preserves unverified paths for local inspection.

## Openbox manager

[Openbox](xps.md#try-an-agent-desktop-with-openbox) on a linked release starts two transient user services on demand. They stay in the desktop slice. Neither reserves a display or consumes a slot. The default XFCE path still works without them.

* `owndesk-manager-REV.service` keeps one connection to the systemd user manager. It checks current jobs and units on request. It forks launch and cleanup helpers in the caller's service after validating the requesting process. It never stores a reusable grant of control.
* `owndesk-workers-REV.service` preloads trusted Python dependencies. A new MCP client gets its own process, project directory and variables. Code goes directly to that worker. The first batch verifies the lease and placement in the matching service. A timeout discards the worker. Check the application state before resuming because running GUI apps can outlive Python variables.

The first request can take the standalone path while the sockets start. Busy locks, an ambiguous state or a prior handoff use the full checks. An acknowledged launch is never automatically replayed. Socket files are private to the Linux user under `/run/user/$UID`. This design prevents accidental cross-session input. All clients of the same Linux account still share its privileges.

To inspect the current release without renewing any desktop lease, run

```sh
rev=$(basename "$(readlink -f "$HOME/.local/lib/owndesk/current")")
systemctl --user list-units "owndesk-manager-$rev.service" "owndesk-workers-$rev.service"
journalctl --user -u "owndesk-manager-$rev.service" -u "owndesk-workers-$rev.service" --since '15 min ago'
agent-desktop monitor --json
```

Idle helpers exit after about three minutes. A connected worker keeps its supervisor alive. An older release can stay pinned until the clients using it disconnect. Leave those clients running during upgrades. If a manager is missing, the next Openbox desktop start can bring it back. Check installation integrity with `./install.sh --verify` before changing services.

## Recover

* **Queue full.** Exit 124 means the wait timed out. Keep the two-slot default until this host's memory and swap justify changing `MAX_DESKTOPS` (1–8) in `~/.config/agent-desktop/config`. The timer checks 30-minute idle leases every five minutes. A full pool can reclaim disconnected idle sessions sooner. Never stop another agent for a slot.
* **Offline.** Check link and gateway, then DNS, SSH policy and tailnet login or device approval. Verify changed host fingerprints independently. No automatic network repair runs.
* **Low storage.** A build needs at least 1 GiB and 8,000 free inodes on both temporary and release storage. Preview `agent-desktop gc --days 7`, review, then add `--apply`. Age starts at build completion. Current, rollback, referenced, busy, pinned, modified, unknown and incomplete trees stay. To pin a verified release under lock use `flock -x "$prefix" touch -- "$prefix/$release/.pin"` with its directory name. Remove only that marker under the same lock to unpin. GC never runs profile `prune`.

## Upgrade or roll back

1. Finish pending handoffs, close clients, stop owned desktops and privately back up stopped profiles, state and configuration.
2. From the new checkout run `./install.sh --dry-run`, `./install.sh`, `./install.sh --verify` and `agent-desktop smoke`. Upgrade checks running and pending units twice. A verified legacy install with inherited write permissions at the default prefix is restricted to its owner.
3. Failed activation attempts to restore both selectors, unit links and timer. If recovery fails, leave clients stopped. Inspect `readlink "$prefix/current"`, `readlink "$prefix/rollback"`, unit ownership and `systemctl --user is-active agent-desktop-reaper.timer`. Preserve incomplete trees.
4. Use `./install.sh --rollback --dry-run`, `./install.sh --rollback` and `./install.sh --verify` to exchange current and rollback. Profiles stay in place. Keep full Git history to verify older installs. When returning to a release without the MCP wrapper, run the new checkout's `./install.sh --print-register --client codex` (or your chosen client), apply the legacy registration and launch with the new checkout's `./bin/agent-desktop scope --new --cwd "$project" -- codex`. Reopen clients after switching.

`./install.sh --uninstall` removes managed links and eligible releases. It retains profiles, downloads, state and protected trees.

## Temporary browser profiles

Use `browser(temporary=True)` for one-off work that needs no saved identity. It selects a second Chrome instance with its own process lock, debugging endpoint, cookies and site storage. Repeated calls reuse that profile for the life of the desktop. Switching back to `browser()` selects the regular profile. Both share the desktop’s clipboard, user account and persistent downloads. This provides profile separation within a trusted account.

The temporary profile lives under the systemd runtime directory, normally on tmpfs. The wrapper requires 128 MiB free there before creating it. It requests a 32 MiB disk cache and an 8 MiB media cache. Those settings do not cap total site data. Large sites and concurrent sessions can still exhaust the user runtime filesystem. Use the regular profile for large workloads and anything that must survive a stop. Closing one tab leaves the profile alive until the desktop stops.

Openbox can use the X-Resource extension to identify an application window that does not advertise a PID. Install `libxres1` for that fallback. A window still has to belong to the launched process or a verified descendant, or meet the existing exited-launcher class fallback. If the owner cannot be established, inspect `windows()` before launching again.

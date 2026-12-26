# Verifying OwnDesk

Run the installed checks only on a fresh, disposable Ubuntu 24.04 machine with Chrome stable from Google's package. The standard public `ubuntu-24.04` GitHub runner has it. No personal profiles, login accounts, API keys or secrets are needed. Throw away the VM after each suite. The runner refuses to reuse the `odverify` user or home.

Use [the test map](#promise-evidence-and-boundary) to find failure evidence, [the archived records](#check-the-archived-evidence) to check the published numbers or [the comparison procedure](#reproduce-the-resource-comparison) to measure a new change.

## Run or replay

On a checkout with GitHub CLI access to this public repository, use the workflow from the branch being checked.

```sh
ref=cloud/owndesk-unattended
gh workflow run ci.yml --ref "$ref" -f suite=installed
gh workflow run ci.yml --ref "$ref" -f suite=extended
gh run list --branch "$ref" --workflow ci.yml
```

A push or PR runs ShellCheck and `tests/run.sh`. Pull requests and pushes to main also run `installed`. The long experiments require an explicit dispatch. The `installed` job clones the versioned source bundle into the disposable account and runs `tests/e2e.sh` on the selected release. A successful standalone dispatch also saves the tested source, commit and SHA-256 for seven days. The `extended` dispatch adds the fast job, independent faults and clipboard jobs, and an installed job with simulations, differential checks, e2e, isolation, soak, four GUI variants and the login exercise. An unscheduled job provides no evidence.

On this branch, `installed` also upgrades from `78da6b0` with its timer active and verifies rollback. The VM needs OpenSSH server installed. After the normal acceptance suite, [the loopback fixture](../tests/verify/ssh.sh) runs a short-lived sshd bound only to 127.0.0.1 with throwaway keys. [The pilot](../tests/verify/unattended.py) checks an actual login outside the delegated cgroup, a synthetic MCP call, zero opens of the login seed, idle supervisor pinning during GC, queue admission and lease-preserving local and SSH observations. It deliberately presents a mismatched host key and fails a disposable service to test reporting. Wall time and caller CPU cover five monitor samples per path. Remote CPU is unmeasured. This fixture never runs as part of installation.

The operating tools adapt ideas from [t3os v0.0.6](https://github.com/pingdotgg/t3os/tree/808d72338a3f6459b57f8f6be5b9ac6f38ce233f), especially the setup plan, named doctor checks, bounded SSH, and explicit selection of the inner agent's identity. OwnDesk uses a fixed remote command, validates the returned fields, keeps its existing allocator and provides advisory network checks. There is no OS imaging or network watchdog.

With an optional Linux Tailscale CLI in PATH, run `python3 -IB tests/verify/tailscale_cli.py`. It points that CLI at a temporary Unix socket with eight synthetic states and checks the exact read-only request and redaction. No daemon, account or live tailnet is required.

For paired suites, `-f control=optimized` selects `3850c0f` (default) and `-f control=main` selects original main at `7235f46`. They are immutable commits, independent of branch movement. The CLI equivalent is `tests/verify/ubuntu.sh compare suite 17 candidate main`. Use the **same** control for the reporter. For original main, pass `--control 7235f46117b46d11222d0162d95fe602c10c90d2` to `report.py`, `browser_report.py` or `first_report.py`. The `profiles` suite also accepts either control, upgrades a stopped authenticated profile, exercises the candidate and then checks rollback, uninstall and reinstall. Every stage requires recognition by the local server and Chrome.

| Goal | One command |
|---|---|
| Exact installed rerun on its original SHA and runner image family | `gh run rerun RUN_ID --failed` |
| Repeat seed 19 of the Calc task alone | `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=gui -f task=office -f seed=19` |
| Grade both releases with the same two sets of six assignments | `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=tasks -f seed=31 -f order=original` |
| Exercise the real allocation, input and takeover races | `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=isolation` |
| Replay process and display faults | `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=faults` |
| Run 1,200 rich clipboard transfers over four concurrent desktops and three starts | `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=transfers` |
| Check divergent Chrome profiles | `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=profiles` |
| Repeat 24 reused-ID lifetimes plus 12 fresh browser starts on two cores | `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=soak` |
| Replay the model and seeded event stream | `python3 tests/verify/model.py --seed 73` |
| Compare a minimized trace to the real CLI using a stub manager | `python3 tests/verify/model.py --cli --events 0start,0take,0disconnect,+1800,0reap` |
| Reproduce a planted error in a disposable copy, expecting a nonzero exit | `python3 tests/verify/model.py --fault accept-stale --events 1start,1stale` |
| Profile both releases, candidate first | `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=profile -f order=candidate` |

On separate clean Ubuntu VMs the equivalent entry points are `tests/verify/ubuntu.sh fast`, `tests/verify/ubuntu.sh installed`, `tests/verify/ubuntu.sh faults` and `tests/verify/ubuntu.sh extended`. A focused GUI replay is `tests/verify/ubuntu.sh gui office 19`. Run as the VM's normal administrator with sudo. The script provisions dependencies and a dedicated login from a bundle of the **committed HEAD**. Include the full original SHA in the checkout for comparison runs. The test user has no access to the checkout's Git remote settings or the caller's environment through the bundle. The machine still has the usual shared filesystem and network.

For an older incident whose GitHub rerun has expired, use the revision in [faults.csv](evidence/faults.csv) on its own disposable VM. For example, on a clean checkout of the branch, `git worktree add --detach ../fault-replay 3828d50 && (cd ../fault-replay && tests/verify/ubuntu.sh faults)` should fail the stale input release check. The same suite on the branch tip should pass. The runner image and signed packages can change over time.

The fast job uses ShellCheck, real Bash and file locks against a fake manager, a pure model, protocol tests and a binary clipboard test on Xvfb, and a GTK dialog on Xvfb with its own bus. No assertion about TigerVNC follows from that job. `python3 tests/verify/model.py --count 100000` generates 40 transitions for each seed from 0 to 99,999. The model checks capacity, identity and ownership after each event. `--cli --count 200 --mutations` compares 8,000 generated steps with temporary copies of the real shell allocator, including simulated passage of time and explicit queue polls. It also runs five dedicated traces before and after mutation. Each mutation overrides one behavior in a disposable copy of the shell helpers. The same trace must pass with production behavior and fail with the expected allocator mismatch. Deletion shrinking reruns the same failure and prints the reduced events. Those four million transitions are simulated.

An additional fixture run in the workspace used `python3 -B tests/verify/model.py --cli --seed 200 --count 2000`. The 80,000 simulated steps included 680 evictions, 9 queue admissions, 77 expired waits, 78 reattachments and 393 timeouts with no allocator mismatch. A start, guard, stop or poll invokes the real shell with a stub manager. Pure clock steps and inapplicable events do not issue shell commands.

I also replayed 40-event generated sequences in disposable shell fixtures. For each row the unmodified allocator passed. The changed allocator failed both the full sequence and the shorter sequence with the same mismatch. These are simulations with real file locks.

| Mutation | Seed | Reduced replay events |
|---|---:|---|
| `accept-stale` | 0 | `1wait,1take,1stale` |
| `overbook` | 1 | `1wait,0wait,+120,2start` |
| `take-connected` | 1 | `0wait,0begin,1wait,1attach,+120,2wait` |
| `reap-batch` | 12 | `1wait,1begin,+1800,1reap` |
| `forget-disconnected-human` | 509 | `0start,0take,0disconnect,+1800,0reap` |

For a full generated replay, use the seed and fault from a row. The second command must fail and print a reduced replay.

```sh
events=$(PYTHONPATH=tests/verify python3 -B -c 'from model import generate; print(",".join(generate(509)))')
python3 tests/verify/model.py --seed 509 --fault forget-disconnected-human --events "$events"
```

### Replay the four-desktop screen timeout

The [failed candidate-first job](https://github.com/imraghavojha/owndesk/actions/runs/49068909162) stopped on a warm key during the first restart of four Chrome profiles. To replay the same installed test from a full clone on a **fresh disposable Ubuntu 24.04 VM**, run the following. The fault may be intermittent. The retained [numeric trace](evidence/round2/failures/49068909162-profile.txt) remains a failure regardless of a later replay.

```sh
mkdir -p work
git worktree add --detach work/rc3-replay e34dc636a937afc60cfca2ed12c47369eeb73c3c
(cd work/rc3-replay && tests/verify/ubuntu.sh profile suite 17 candidate optimized)
```

Check the last `disk`, `chrome`, `settled` and `mcp-error` events. In this sequence the four initial pastes changed the display. After settling, the next stage sends the six keys concurrently across the desktops, one key per desktop per step. A four-second wait sees only the center pixel. The field check follows the entire trace and did not run here. A future diagnostic should record per-desktop booleans for window, page, field focus and matching text, plus browser process counts after a failed acknowledgment, before cleanup. Keep contents and profile paths private. Do not repeat the input automatically.

### Reproduce the X connection failure

The same updated protocol test run against two clean source trees caught the historical error. After a deliberately interrupted Ctrl-drag and a closed PyAutoGUI display, the headless Xvfb observer saw the inputs released, then queried the window list in a new batch. The old worker failed that read with `Xlib.error.ConnectionClosedError`. The repaired one reported no windows and passed the rest of the suite. This checks the text path's independence. PyAutoGUI itself may still require a new worker if its display was deliberately closed.

On a **disposable test account** with the fast job prerequisites, use a full clone that contains both commits. The first command is expected to fail at that particular assertion. Run the second even after the expected failure. This replay uses Xvfb. The separate installed suite covers TigerVNC.

```bash
mkdir -p work
replay_window_read() (
  set -eu -o pipefail
  dir=$(mktemp -d work/window-read.XXXXXXXX)
  git archive "$1" bin config lib mcp tests | tar xf - -C "$dir"
  git show b1ab44b:tests/protocol.py > "$dir/tests/verify-close.py"
  cd "$dir"
  ./mcp/build-venv.sh
  tests/client.sh
  xvfb-run -a -s '-screen 0 1280x800x24' mcp/.venv/bin/python -B tests/verify-close.py
)
replay_window_read e99abd9
replay_window_read b1ab44b
```

### Reproduce a fresh lease conflict

The [rc.2 incident](https://github.com/imraghavojha/owndesk/blob/b90afc9d075d0c2055d65117cbf594189882aca8/docs/round2.md#why-this-candidate-is-superseded) stopped a browser trace. A focused check independently reproduces a specific cause of the same busy response. It does not establish who held the lock in that run. `08d9eb7` contains the extra checks and the old implementation. In a full clone on a disposable test account the first lifecycle test below must fail with `Fresh lease blocked an MCP call`. The second uses the corrected checkout and must pass. The test manager is a stub with real leases and file locks.

```bash
mkdir -p work
git worktree add --detach work/before-sweep-fix 08d9eb7d847eb7960271e6e469239bd7ec140327
(cd work/before-sweep-fix && tests/lifecycle.sh)
tests/lifecycle.sh
```

For the installed case on a **fresh disposable Ubuntu 24.04 VM** run `(cd work/before-sweep-fix && tests/verify/ubuntu.sh faults)`. The failure occurs in `reaping` at the five-second timeout. On a different fresh VM run `tests/verify/ubuntu.sh faults` from the corrected revision. The sweep of a recently used desktop must return while a separate thread could still hold the pool lock. Its worker variable must remain available. The existing tests for expired idle leases, locked batches, connected clients and disconnected viewers remain required. No retries or sleeps are needed to schedule this race.

## What actually runs

`tests/verify/ubuntu.sh` starts a oneshot **test controller** under `user@UID.service`. The normal installer, CLI, reaper timer and release selector are used. No fixture is installed into a production unit. `tests/verify/inside.sh` compares all packaged files against the committed checkout, including the installer's service path substitution. It also checks that the active reaper timer belongs to this release before `tests/e2e.sh` runs. The controller independently inspects systemd properties, cgroup members, executable paths, the service file, VNC socket, display, bus, limits and Chrome's profile owner. `tests/verify/check.py` only forwards fixed diagnostic categories, numeric events and source locations. A skip, no completed checks or a nonzero exit fails the job.

1. The CLI resolves the thread, checks the ID map and takes input and allocation locks. `lib/common.sh` counts live units and queued starts. `lib/session` evicts one eligible lease or the caller queues. Release and takeover use `lib/handoff.sh`. A detached viewer leaves a pending handoff until explicit release.
2. `agent-desktop@.service` runs `_service-start` in `agent-desktops.slice`. The session builds the per-thread XDG directories, D-Bus activation list, profile and Xauthority. It reserves an X number through service cleanup, starts Xtigervnc, accessibility, XFCE and a socket listener, then notifies readiness. The first launch or recording replaces `systemd-socket-activate` with `lib/apps.py` in that same process. The launcher starts applications and recording processes inside this cgroup.
3. The registered Python entry point `mcp/server.py` verifies the thread and uses exec to replace itself with the Rust stdio supervisor built from `mcp/front.rs`. It exposes one `python` tool. The front holds the client lock, serializes a batch and obtains `_env`. `mcp/worker.py` checks the lease and display through `_guard` and joins the service cgroup. It acknowledges the batch before executing it. A lost reply after acknowledgment must never cause an automatic retry. Native reads resolve the foreground and window identity on X11, then `mcp/accessibility.py` queries that private AT-SPI bus in a bounded subprocess. `browser()` checks the profile's Chrome PID and fresh debug endpoint before connecting Playwright. `lib/text.py` handles Unicode paste and selection restoration.
4. A clean stop requests window close, recording finalization and browser shutdown. Systemd terminates the group. `lib/stop-clean.py` checks for remaining desktop processes. `lib/prune.py` handles expired profiles and caches. Tests check empty groups, released locks, X sockets and old process identities separately from the CLI exit status.

All desktops share a Unix user. The assignment and takeover checks protect ordinary workflows and reject accidental drift in the supported helpers. A program running as that user can still read its files, open X displays or call other tools directly.

## Promise, evidence and boundary

The test names below are relative to [tests](../tests). Each run links to the revision it tested. The table includes original failures and their successful replays. See [the experiment log](experiments.md) for the release decisions and [the first comparison](results.md) for the earlier release. See [candidate results](round2.md) for the frozen build.

| Promise | Check and evidence | What remains outside the check |
|---|---|---|
| One Python tool, lazy startup, persistent variables, text by default | `wire.py` checks protocol negotiation, malformed calls and cancellation with a blocked output pipe. `protocol.py` on Xvfb checks discovery before the first attach, text and PNG blocks, crops, pixel values, a changed frame, truncation and text reads after closing PyAutoGUI’s X connection. `live.py` checks a real first launch. [Installed](https://github.com/imraghavojha/owndesk/actions/runs/48958365742) | The SDK test client does not prove every editor's MCP integration. |
| One desktop per ID, isolated X11, bus, clipboard, screenshots and input | `verify/isolation.py` races concurrent CLI and MCP starts. Unique colors, GTK entry values, AT-SPI text, saved text and clipboard labels must agree for 1, 2, 4 and 8. Then it opens that many Chrome instances, sets distinct accounts at the same origin and reads them in reverse order. [Two-core grid](https://github.com/imraghavojha/owndesk/actions/runs/48968418864) `verify/faults.py` redirects the process environment on purpose. [Four wrong outcomes](https://github.com/imraghavojha/owndesk/actions/runs/48958050444) and [all four corrected](https://github.com/imraghavojha/owndesk/actions/runs/48958363577) | The checks cover cooperative tools. They cannot enforce a security boundary between arbitrary programs sharing a UID. |
| No delivery to a newly focused window or a vanished dialog | `verify/faults.py` stalls the old clipboard owner, changes focus and requires zero entering either file, then checks a deliberate retry. [Failure](https://github.com/imraghavojha/owndesk/actions/runs/48955883538) and [replay](https://github.com/imraghavojha/owndesk/actions/runs/48956146564). `busy-dialog.py`, `protocol.py` and `verify/isolation.py` cover covered controls, changing titles, transient focus and closed dialogs. | X11 does not make a focus check and a subsequent keystroke atomic. Custom canvas controls may have no accessibility tree. |
| Queue the third caller at two busy desktops, honor deadlines, evict only eligible work | `lifecycle.sh`, `verify/model.py` and `verify/fixture.py` test stop, start, pending jobs, leases, client and batch locks and oldest-first eviction. Five copy-only mutations fail. `live.py` and `verify/isolation.py` exercise real locks, a timeout and a successful queue. [Stress](https://github.com/imraghavojha/owndesk/actions/runs/48957951826) | The simulated clock covers the full 30-minute boundary. Installed tests age only synthetic leases. No FIFO guarantee. |
| A background idle check leaves recent work available | A [fresh lease replay](#reproduce-a-fresh-lease-conflict) checks the real nonblocking batch lock. Another probe renews an expired lease before the stop decision. [Fast failure](evidence/history/reaper/49068407032-fast.txt) and [installed failure](evidence/history/reaper/49068407518-faults.txt). The installed fixture keeps an unrelated allocation in progress while reaping a fresh desktop, then reads back the original Python variable. | Old logs tagged multiple refusals as takeover. They cannot identify the original lock owner. An expired lease or a real concurrent batch can still overlap an incoming call. |
| A call that dies cannot repeat an acknowledged action or leave a key pressed | `verify/faults.py` observes held keys and buttons through worker death, client disconnect and viewer takeover. `protocol.py` checks deadlines, cancellation and termination. `verify/isolation.py` kills a worker after typing one character and holding Shift and a button. A separate X client checks the keymap and the file must contain the character exactly once. A [delayed release](https://github.com/imraghavojha/owndesk/actions/runs/48967615670) from an obsolete worker also has to [leave the new session alone](https://github.com/imraghavojha/owndesk/actions/runs/48967912357). [Installed](https://github.com/imraghavojha/owndesk/actions/runs/48957018053) | This does not make an arbitrary multi-step script transactional. A human must inspect uncertain application state. |
| Human takeover, listener loss, reattachment and explicit release | `e2e.py` waits for the target color, types through noVNC and checks the returned framebuffer in a separate sandboxed Chrome, disconnects, checks input denial and reattaches. `verify/isolation.py` tests the pending marker after both client and listener exit. `live.py` checks timeout. [Installed](https://github.com/imraghavojha/owndesk/actions/runs/48958365742) | Synthetic viewer only. No human, external network or authentication provider. View-only is a client preference. |
| Valid recording before takeover, interruption and shutdown | `e2e.py`, `live.py` and `verify/faults.py` require decodable frames, kill ffmpeg and validate its replacement. [Invalid file](https://github.com/imraghavojha/owndesk/actions/runs/48955883538), [dead child](https://github.com/imraghavojha/owndesk/actions/runs/48957492404) and [fixed](https://github.com/imraghavojha/owndesk/actions/runs/48957734598) | A killed encoder can lose its unfinished recording. Tests check cleanup and recovery. |
| Seed only from a stopped login and preserve independent sessions | `lifecycle.sh` checks exclusions and existing destinations. `verify/faults.py` pauses a copy while reopening login. [Overlap](https://github.com/imraghavojha/owndesk/actions/runs/48955883538) and [serialized](https://github.com/imraghavojha/owndesk/actions/runs/48956146564). `verify/profiles.py` uses a local HttpOnly cookie, two diverging profiles, a pre-existing one, one started during login, cache pruning, a browser crash and 14 observed authenticated or anonymous page reads on the candidate. The [original release](https://github.com/imraghavojha/owndesk/actions/runs/48967286290) creates the pre-existing account and a custom XFCE setting first. A [linked destination](https://github.com/imraghavojha/owndesk/actions/runs/48963033601) changed a sibling's preferences. The [replay](https://github.com/imraghavojha/owndesk/actions/runs/48963382227) requires no change and no launch. [Installed](https://github.com/imraghavojha/owndesk/actions/runs/48956614629) | Synthetic cookies cannot cover site-bound device keys, real MFA or a site's revocation policy. |
| Release resources without losing saved work | `verify/soak.py` reuses two IDs through 12 cycles. It checks old PIDs, cgroups, sockets, locks, open descriptors and every recorded character. A second phase checks the first paste with other editable apps in front. The standalone soak, isolation and GUI jobs are pinned to two cores. The extended suite runs the same checks on the full runner. `verify/faults.py` reclaims a dead X lock. [Worker zombie](https://github.com/imraghavojha/owndesk/actions/runs/48955072661), [replay](https://github.com/imraghavojha/owndesk/actions/runs/48955265981) and [soak](https://github.com/imraghavojha/owndesk/actions/runs/48956090122) | Bounded test. A forced stop cannot save arbitrary unsaved documents. |
| Concurrent clients do not abandon or interrupt a drag | `tests/protocol.py` and `verify/faults.py` check a failing reader, two gestures, owner death during a read, takeover and the first batch after release. [Miss](https://github.com/imraghavojha/owndesk/actions/runs/49053125750) and [replay](https://github.com/imraghavojha/owndesk/actions/runs/49053220581) | Advisory input ownership assumes cooperative clients. Simultaneous deliberate control of the same key has no independent physical state. |
| One complete Chrome paste and the original rich selection | `verify/transfers.py` checks trusted events, focus and exact Unicode text in Chrome and reads the saved formats via X11 after each group. `verify/faults.py` holds the page in paste for 3.05 s, checks a limited field and reconnects through takeover. [Misses](https://github.com/imraghavojha/owndesk/actions/runs/49053479907) and [delayed replay](https://github.com/imraghavojha/owndesk/actions/runs/49054109814) | A matching insertion from Chrome ends the wait. A canceled, transformed or unobservable paste can take four seconds. A page blocking longer can still miss input. Always read back before retrying. |
| Install and uninstall without clobbering profiles or a running release | `lifecycle.sh` tests a fixture install, queued selection, refusal and uninstall. `verify/inside.sh` switches real installed releases between comparison arms. [Matched run](https://github.com/imraghavojha/owndesk/actions/runs/48957450510) | No edits to real Codex or Claude settings. |
| Complete useful work using only the assigned GUI | `verify/gui.py` and `verify/tasks/` grade a form, Galculator, Unicode editing, web-to-editor transfer, worker interruption and Calc to PDF. [Early failures](https://github.com/imraghavojha/owndesk/actions/runs/48955321206) and [stricter graders](https://github.com/imraghavojha/owndesk/actions/runs/48957331960) | Deterministic scripts check correctness. Model task success remains unmeasured. |

The historical links in the table preserve the first failing cases. The [second-round experiment log](https://github.com/imraghavojha/owndesk/blob/cloud/owndesk-release-candidate/docs/round2-experiments.md) records later failures, including incomplete Chrome input, renderer crashes, busy Calc dialogs, library imports and worker disconnects.

## Tasks and evidence handling

The original [benchmark](benchmark.md) gives historical context, including 38/40 on a different machine and task set. The `gui` suite checks the branch once. The `tasks` suite runs original and candidate on the same two cores with the same inputs and scoring rules, then repeats with the next seed. Use `-f order=candidate` to reverse the order on a fresh runner. Each task gets a new desktop. The local site, submission receipt and desktop paths are fresh per session. Adjacent rounds share task values. An incomplete round or any failed grade fails the comparison. The extended suite checks the candidate with four successive seeds.

The tasks use Mousepad and LibreOffice Calc from Ubuntu. A loopback server generates and retains submissions. A calculator run must leave the real Galculator process active. The observer clears any supplied clipboard value and requests a fresh copy. Both editing tasks must save the intermediate draft. In the recovery task the observer kills the worker after the draft, verifies exit on a pidfd, and requires the old process entry gone by the final check. An independent fault test requires the idle parent to reap without any further calls. Unicode notes, transferred receipt IDs and saved recovery files are read again after stop. The office case starts with a blank ODS, types formulas through Calc and exports through the visible PDF toolbar and chooser. The observer checks ODS formulas and values, a single page, word bounds, row order, column placement, text and rasterized ink. It cannot prove every pixel is typographically perfect.

The driver sends only validated literal GUI operations to the normal `python` tool. The allowlist binds launch commands, paths and navigation to the task. The fixture and grader run outside the worker. A negative control must fail for a duplicate submission, wrong delivery, off-by-one calculation, truncated note, constant or wrong cell reference with the right cached value, blank raster, misplaced total or wrong label. `check_grading.py` also exercises direct file writes, shell commands, imports, arbitrary JS, alternate URLs and shortcut escapes. The gate reduces mistakes. Allowed GUI clicks and typing can still reach unintended functionality on a shared Unix account. A successful grade alone cannot establish how untrusted code reached a state.

Counts include typed characters, launches, key combinations, clicks and individual web actions. A paste counts once. Reads are separate. The soak counts typed keys independently. No action rate, throughput or historical score is a performance target.

To replay the misplaced-total control locally after building the test venv, extract the original grader into a fresh work directory. The first Python invocation should fail with `visible accepted a wrong result`. The second should pass. This control uses synthetic word boxes and a synthetic raster. The installed task also opens a real PDF through Poppler.

```sh
mkdir -p work
copy=$(mktemp -d work/grader.XXXXXXXX)
git archive ccb9ba9 tests/verify/tasks | tar -xC "$copy"
git show 8c7387d:tests/verify/check_grading.py | PYTHONPATH="$copy/tests/verify" mcp/.venv/bin/python -B -
mcp/.venv/bin/python -B tests/verify/check_grading.py
```

The last 100 numeric events per installed suite or task round and a fixed allowlist of reports can be uploaded for seven days. A failed deterministic task may retain one synthetic screenshot per task up to 1 MiB. No login, handoff or profile screenshots, recordings, URLs, browser data, journal text, raw command arguments or model responses are uploaded. The shell profiler records timestamp, process identity and source coordinates locally and exports only aggregate times. Never enable shell xtrace or print failed subprocess output for login or takeover. The branch keeps aggregate resource measurements and diagnostic counters for review after artifacts expire.

## Check the archived evidence

### Release candidate

See the [rc.1 archive](https://github.com/imraghavojha/owndesk/blob/a97466f4a64435547cd519615723c492514cc28c/docs/round2.md) for the first freeze and the [rc.2 archive](https://github.com/imraghavojha/owndesk/blob/b90afc9d075d0c2055d65117cbf594189882aca8/docs/round2.md) for the maintainability pass and the browser failure. The following commands apply to **rc.3** after the reaper correction.

The [review](round2.md) names the exact source commit and [measured control builds](evidence/history/README.md). The evidence was added **after** the freeze. Use the review branch for these offline commands. To regenerate the installable bundle from the same checkout, pass the frozen SHA explicitly. An Actions dispatch on the later documentation commit would package that later revision.

```sh
mkdir -p work
tools/source-bundle.sh work/rc-source e34dc636a937afc60cfca2ed12c47369eeb73c3c
echo '2a4361c78a881440273325360c9458d31ade6aa953fbe8efc6fca2e2956eb644  work/rc-source/owndesk-0.1.0-rc.3.bundle' | sha256sum -c -
python3 -B docs/evidence/round2.py check
python3 -B docs/evidence/challenge_round2.py
python3 -B docs/evidence/round2.py attempts > work/attempts.csv
cmp docs/evidence/round2/attempts.csv work/attempts.csv
python3 -B docs/evidence/grades.py > work/grades.csv
cmp docs/evidence/checks/grades.csv work/grades.csv
```

The [run inventory](evidence/round2/runs.csv) gives the SHA-256 of each **uncompressed** JSONL payload. Files are in `docs/evidence/round2/SUITE/RUN_ID.jsonl.gz`. The reader checks the inventory digest, file set, release identities and grades. A consistency check can pass with accurately recorded product failures. Inspect [attempts](evidence/round2/attempts.csv) for CI results, observed rows, misses, missing rows and inclusion. The `unrun` column counts planned rows that never reached the artifact. For example, an arm can abort while attempting the first start, before it can write a row. An incomplete VM contributes no timing comparison. The `failures` column lists negative **rows**. An empty cell can accompany a CI failure. The [screen timeout](#replay-the-four-desktop-screen-timeout) occurred before the first diagnostic row was saved. Use the [failure table](release-measurements.md#failed-and-incomplete-workflows) for those cases. Complete first-input sequences retain their misses. The first-input timing distribution for the `cold_ms` metric covers correct interactions. The `attempted_ms` row also includes measured unsuccessful attempts. The task reader checks each seed, release, final grade and action total against [retained events](evidence/checks/). It cannot regrade a deleted desktop offline. Rerun the installed suite for that.

To inspect a single comparison or produce the full CSV for either control, use the plan name in the inventory. Each summary is independent. An individual first-input report exits nonzero for missed inputs. A suite with no complete match has no timing distribution and exits nonzero. Preserve the diagnostic on stderr.

```sh
python3 -B docs/evidence/round2.py compare --control main > work/main.csv
python3 -B docs/evidence/round2.py compare --control optimized > work/optimized.csv
python3 -B docs/evidence/round2.py web --control optimized > work/optimized-web.csv
python3 -B docs/evidence/round2.py first-pressure --control main > work/main-first-pressure.csv
```

The same commands accept `profile`, `first`, `endurance`, `pressure`, `budget` and `reclaim`. The [experiment record](round2-experiments.md) also includes failures on the way to the final version. [Historical Luna results](evidence/history/luna.csv) refer to separate, earlier builds and use their own per-task grading.

### First round

The files directly under `docs/evidence/` compare the earlier control `7235f46` to the first optimization branch. Use its full SHA when reading the original data.

The [run records](evidence/) support an offline review with the Python standard library. Each comparison file is named after its GitHub run and contains a complete alternating series on one VM. The first command below rejects missing or failed samples. The next two reproduce [the comparison CSV](evidence/comparison.csv) byte for byte. Run these from the repository root.

```sh
mkdir -p work
python3 -B tests/verify/report.py docs/evidence/*.jsonl.gz --control 7235f46117b46d11222d0162d95fe602c10c90d2 --metric whole_mib --metric cold_ms
python3 -B docs/evidence/summarize.py > work/comparison.csv
cmp docs/evidence/comparison.csv work/comparison.csv
python3 -B docs/evidence/challenge.py
python3 -B docs/evidence/idle.py
python3 -B tests/verify/report.py docs/evidence/*.jsonl.gz --control 7235f46117b46d11222d0162d95fe602c10c90d2 --csv > work/all-metrics.csv
git show e99abd9f8c0c345c74220965e6445e0fdee9ea88:tests/verify/study.py > work/study.py
for file in docs/evidence/diagnostics/*-study.jsonl.gz; do
    gzip -dc "$file" > work/study.jsonl
    PYTHONPATH=tests/verify python3 -B work/study.py work/study.jsonl --historical || exit 1
done
```

The [challenge](evidence/challenge.py) checks an original record and a clean copy, then requires rejection of 15 bad comparisons for their specific errors. It uses temporary files. Run it by itself with `python3 -B docs/evidence/challenge.py`.

The CSV lists sample counts for each arm, pooled p50, nearest-rank p95 and sample standard deviation. For each VM, subtract the original median from the candidate median. `paired_delta_p50` is the median of these differences. The last three columns count VMs where the candidate median was lower, equal or higher. This keeps all of one VM's actions together. A positive difference in available memory has a different meaning from a positive difference in CPU cost.

[Task observations](evidence/tasks.csv) are numeric outcomes matched to each assigned seed, round and release in the installed job logs. [Fault observations](evidence/faults.csv) retain numeric fields for seven probes that once failed on a real desktop. Each row lists the run, job, commit, job outcome, event and field. Compare a field with its namesake on the passing revision. For example, `paste-interrupted,other` changed from 1 to 0 and `paste-interrupted,rejected` from 0 to 1. `stale-cleanup,preserved` must be 1. These incident records include earlier development commits. The performance comparison uses only the two revisions in the [results](results.md).

### Retired trials

The [pre-cleanup snapshot](https://github.com/imraghavojha/owndesk/tree/a97466f4a64435547cd519615723c492514cc28c/docs) keeps the previous report, all 83 workflow results and the former diagnostic drivers. For that report use a separate checkout at `a97466f4a64435547cd519615723c492514cc28c` and run its offline commands there. No account or VM is needed to read stored data.

To repeat an old experiment, find its exact workflow revision in [the index](evidence/history/runs.csv). The trial definitions changed as decisions were made. The first-round study records above use a pinned reader that still understands those fields. To run the last version of the old allocator, Python and Node comparison, use the following on one **fresh disposable Ubuntu VM**. The previous `profile` command on a different fresh VM includes the startup XML, trim and arena trials. Never run the VM scripts on a personal system.

```sh
mkdir -p work
git worktree add --detach work/retired e99abd9f8c0c345c74220965e6445e0fdee9ea88
(cd work/retired && tests/verify/ubuntu.sh study suite 17 original optimized)
```

On the archived checkout, run `python3 -B tests/verify/study.py PATH_TO_EXTRACTED_METRICS_JSONL` to check a matching study artifact. The [maintainability review](maintainability.md) explains why those trial controls were retired.

## Verification approach

The [AI Engineer page](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine) was unavailable from the workspace. I read the [full English caption transcript](https://github.com/s-hiraoku/hiraoku-software-garden/blob/1b23552bddd6af3ebf989d440c97a9efe900fc11/docs/references/sources/all-code-is-slop/O_zcc6Xl12g_transcript.txt) of Lauren Tan's *All Code Is Slop (Except Mine)* through 17:14. The work applies the talk's sequence of turning corrections into durable checks (03:12), mapping features and giving the system a CLI (10:20), testing properties against a model (10:54–11:46), making states explicit (13:03) and establishing verification before automation (15:28). Here those ideas led to replayable lifecycle traces, real fault injection and independent observations of user-visible results.

## Browser and pressure checks

Use `gh workflow run ci.yml --ref cloud/owndesk-release-candidate -f suite=web -f order=original` and repeat with `-f order=candidate`. Replace `web` with a suite name from this table. Each dispatch gets its own Ubuntu VM. The test user, including the controller, runs with two logical CPUs on distinct cores and a two-CPU quota. Installation verifies the packaged code, selected service files and active timer. A missing capability fails the workload.

| Suite | Work sampled on each VM | What can fail |
|---|---|---|
| `first` | 112 concurrent cold inputs across 1, 2 and 4 displays, fresh and returning, with and without a competing editor | The field, window and page must all have focus. A Unicode marker belongs to just one display. Exactly one trusted paste, beforeinput and input must arrive, with two key-downs and two key-ups. The GTK editor must stay empty. |
| `first-pressure` | Same 112 attempts, with `MemoryHigh` active before the starts. The one, two and four desktop slice thresholds are 440, 740 and 1,330 MiB, or 460, 790 and 1,450 with the editor | Each series must actually cross its threshold and stall. A new read after an error observes the field and event counts without repeating the action. |
| `web` | 1, 2 and 4 desktops with three tabs apiece, four orders per desktop on both fresh and returning profiles. 112 orders per release on each VM | Each exact order, receipt, saved draft and download must match. Verify the rendered chart and reload both saved states after 30 s of quiet. Repeat visits use the same origin and profiles. |
| `pressure` | Two desktops, 16 orders each, 840 MiB desktop slice high threshold with swap permitted | A test without actual reclaim pressure fails. Read PSS and SwapPss together. |
| `reclaim` | As above, 920 MiB high threshold and no swap for desktop services | The reader checks both limits, memory stalls, swap use and OOM events. The MCP supervisors run outside the slice and remain in the reported totals. |
| `budget` | As above, 1,000 MiB high threshold with no swap. The two MCP supervisors start in transient scopes inside the same slice | Verify supervisor placement through cgroups and require both supervisors for the whole measured interval. |
| `endurance` | One pair of two live desktops. Each desktop places 97 orders, one every 20 s over 32 minutes | Check the transaction sequence, live Chrome children and PSS at checkpoints. Query actual XFCE settings every eight minutes and verify final state after the idle period. |

`MemoryHigh` triggers reclaim and throttling. It allows usage above the threshold. It differs from the pool's hard limit. In the three order stress suites, desktops and tabs open before reclaim starts, then the limit remains through settling, idle, orders, quiet and verification. Lifecycle CPU includes start and stop. In the first-input suites, clients negotiate the tool before the simultaneous calls. Use `compare` for cold latency that includes client startup and tool discovery.

The local catalog has a 480-row table, cross-site iframe, filtered search, modal order form, browser-managed CSV download, canvas chart computed by a web worker, localStorage and IndexedDB. The test keeps Playwright references to all three tabs. The server checks ordering by desktop independently of the browser. The observer grades download bytes and rendered colors. `faults` also checks a real Chrome PDF, service worker, popup, editable content, native AT-SPI controls, survival of unsaved work after a neighboring renderer crash, reselection of a busy tab and Page cleanup after a window closes. These fixtures cover local interaction and rendering. They cannot measure behavior on arbitrary remote sites, account providers or extensions.

Download `evidence-SUITE` into a separate subdirectory per run. Keep unrelated comparisons in separate directories. For example, after collecting web samples under `work/web` and simultaneous starts under `work/first-pressure`, run

```sh
python3 -B tests/verify/browser_report.py work/web/*/browser.jsonl
python3 -B tests/verify/first_report.py work/first-pressure/*/first.jsonl
```

The browser report rejects incomplete or failed comparisons. The first-input report shows both attempts and verified successes and exits nonzero for misses. Partial results stay in the run inventory. Never infer success from an empty job, missing artifact or unrun sample.

## Reproduce the resource comparison

The default control is the previous optimized release, `3850c0fb7bb1e76729d669172952ab87383b0400` from `cloud/owndesk-verification`. Use `-f control=main` to select the original `7235f46117b46d11222d0162d95fe602c10c90d2` and pass that SHA to the report with `--control`. Keep the control and candidate in the same repository. Start two fresh public Ubuntu runners with opposite first releases.

```sh
ref=cloud/owndesk-release-candidate
gh workflow run ci.yml --ref "$ref" -f suite=compare -f order=original
gh workflow run ci.yml --ref "$ref" -f suite=compare -f order=candidate
gh run list --branch "$ref" --workflow ci.yml
```

For each completed run, substitute the actual run number for `RUN_ID`. Use one directory per VM. Run the summary on only the matched files for a single candidate.

```sh
gh run download RUN_ID -n evidence-compare -D work/RUN_ID
python3 tests/verify/report.py work/*/metrics.jsonl --metric whole_mib --metric cold_ms
python3 tests/verify/report.py work/*/metrics.jsonl --csv > work/samples.csv
```

`baseline` runs the original once for diagnosis. `pair` is a short alternating run at one desktop. `compare` uses 96 samples on **each** fresh VM. It switches the installed release four times, A/B/A/B or B/A/B/A. Each arm covers 1, 2 and 4 desktops, fresh and returning profiles and four workloads. A is the selected control. B is the requested checkout. An installation occurs before each arm. No desktop, worker or browser starts before its timer. The same test driver runs both. Profiles are unique to the arm, condition and round, with the fresh sample's state retained for its returning sample.

- **Bare** times the CLI, then captures and decodes a nonblank full desktop. There is no MCP client.
- **Idle** starts MCP, discovers the tool, starts the desktop and requires the exact empty app list. Its six warm calls read the window list.
- **Native** starts a GTK entry. **Chrome** starts the installed browser and loads a local data page. Both time a first Unicode paste to a visible color change. Six more keys must each change the visible color. The independent end check requires the exact text and final frame. The native case also requires the text in AT-SPI.
- A single native desktop also times handoff and explicit release, with a second idle window while the listener is active. This does not simulate a continuously streaming viewer. At two native desktops a third joins the queue with zero eviction grace. Timing starts with both clients still attached, includes a retiring client and stop, and ends after readiness. The retained client and file must still be correct.

For multi-desktop measurements, cold starts are sequential into a growing pool, and warm inputs run concurrently across the entire pool. The separate isolation job races starts. Every desktop settles for at least six seconds after the last start. Then the runner samples eight seconds of idle CPU. The trace also includes text reads and one explicit full-screen view per client. A native or Chrome warm time includes PyAutoGUI's ordinary pause. The first VM-wide startup can pay for uncached system libraries. It remains in the sample. All timing is wall time unless labeled CPU seconds.

The per-user cgroup is limited to two logical CPUs on distinct cores with a quota of two CPU seconds per second. The desktop slice and individual units retain the installer limits. Readings include the following.

| Series | Scope |
|---|---|
| `whole_mib` | Sum of proportional set size from `smaps_rollup`, including the desktop stack, browser children, MCP processes and shared user services. Excludes the test driver. |
| `per_desktop_mib` | One service group plus its MCP front and any associated listener. Shared overhead is reported separately as `shared_mib`. |
| `direct_mib` | OwnDesk code in the stdio front, worker, launcher, session shell and clipboard holder. The Node Playwright driver is reported separately. |
| `stack_mib` | All per-desktop costs including X, XFCE and Playwright, excluding the GTK probe, Chrome and shared user overhead. `display_mib` is just Xvnc, session manager, settings, window manager, panel and desktop. |
| `idle_cpu_s`, `trace_cpu_s`, `start_cpu_s` | Whole user slice CPU deltas less the controller's own process CPU. Includes helpers and work done in other processes. The controller's subprocesses can add a small overhead. |
| `*_direct_cpu_s` | Direct live thread scheduling time plus waited-for child CPU in clock ticks. Linux counters cannot assign every exited thread or helper to phase boundaries. `direct_pre_idle_cpu_s` includes settling. `*_schedules` is dispatch count, a proxy for wakeups. |
| `slice_peak_mib`, `slice_peak_growth_mib`, `service_peak_mib` | Cgroup high-water marks, including file cache, kernel charges and, for the user slice, test controller and previous installations. Growth uses the pre-sample total. These counters and process PSS answer different questions. |
| `host_psi_*`, `host_available_mib`, `host_swap_growth_mib`, `disk_*_mib` | Host memory stall deltas in microseconds, available memory, change in used swap, and net allocated blocks under the selected desktop data, state and runtime directories. |
| `cold_ms`, `warm_ms`, `queue_ms`, `stop_ms` | Start to first checked result, action to visible result or text response, queue admission to readiness, and explicit stop after client disconnect. `disconnect_ms` measures the disconnects separately. |

A short-lived observer outside the measured slice reads numeric counters for **only** the disposable UID's cgroup. Chrome's renderer sandbox can deny those PSS reads to the user. The observer takes no user-supplied paths, process IDs or commands and exits with the test controller. The process inventory and memory reads are sequential. An exit between them increments the `vanished` counter and can leave a transient process out of that PSS reading. A missing required process or unreadable memory is a hard failure. The report rejects failed, missing or reordered samples, nonalternating arms, unsupported slice peak reset, mixed releases, changed limits and unreconciled desktop totals. The slice peak requires a kernel with per-file cgroup v2 peak reset support, as on these hosted Ubuntu runners. Use the original CI failure and partial artifact to investigate an incomplete run. A truncated run cannot establish a speed or memory improvement. CSV includes the sample count, median, nearest-rank p95, sample standard deviation, minimum and maximum. Fewer than 20 observations make p95 the maximum. Multiple observations on one VM are correlated.

The `profile` suite runs outside the timed comparisons. It records shell source coordinates and inclusive time, process starts, memory mappings, Python import cost, GTK visuals, and screenshot copy and encoding costs. It compares effective XFCE settings and persisted property values and types on the real installations. On a returning worker after native and browser work it compares all decoded bytes of five flat and five high-entropy full frames and records supervisor and worker PSS before and after a text-only response. Six GTK launches exercise the application helpers separately. See [retired trials](#retired-trials) for the earlier clean-connection probe and allocator permutations.

### Matching activity across desktops

The main comparison uses the same six-second pause after the **last** startup on each side. Faster startup narrows the gap between the oldest and newest app. As a result, four idle text fields may have different amounts of cursor activity during that observation.

Starting at `ccb9ba9`, a separate diagnostic in `profile` runs the two installed releases in the requested order. It records the GTK blink settings and uses four desktops for the native and Chrome workloads. Each runs the standard checked first action. It observes eight-second idle periods starting approximately six and twenty seconds after the last action. Next, it sends one new key concurrently to all four, checks four visible acknowledgments and repeats both observations. It verifies the final values and stops every desktop. These accounts and timing records are separate from the 96-sample comparison. All visual settings stay in place.

From `e1d4635` onward, the same diagnostic also covers two full minutes after the concurrent key. The first includes the two short observations following the key. The second is an uninterrupted 60-second interval, with process and memory snapshots only at its boundaries. The test records whether the reaper timer fired during that interval and checks that all expected processes are still present. The service limits and normal timer remain active.

The same diagnostic repeats the four-browser workload once on fresh profiles and three more times after stopping and restarting those profiles. It groups allocated bytes by file category after each stop and checks the result against the total under the desktop data directories. Only aggregate counters are retained. In the `profile.jsonl` artifact, `idle_windows` holds the observation intervals and `disk_bytes` holds these category totals.

## Agent evaluation

The [second-round report](https://github.com/imraghavojha/owndesk/blob/cloud/owndesk-release-candidate/docs/round2.md) covers the pre-release GPT-6 Luna Medium trials relayed through the installed MCP interface. These used fresh subagents and independent final-state checks. The elapsed measurements include relay delays.

### Optional paid provider

**Unverified.** The offline control in `tests/verify/check_agent.py` does not contact any model. No model or budget is inferred from the historical benchmark. The real adapter is manual only and refuses CI. It sends synthetic task instructions, tool definitions, returned text and requested images to the named Responses API model. Use only a separately authorized model with medium reasoning support and an approved cost ceiling.

On a new disposable Ubuntu VM, the administrator supplies `OPENAI_API_KEY` through the environment, `OWNDESK_EVAL_APPROVAL=approved`, `OWNDESK_EVAL_MODEL`, `OWNDESK_EVAL_USD`, `OWNDESK_EVAL_MAX_CONTEXT` and the upper uncached USD rates `OWNDESK_EVAL_INPUT_PER_MILLION` and `OWNDESK_EVAL_OUTPUT_PER_MILLION`. Use the provider's full maximum input context and worst applicable prices, including long-context and image pricing. The cap depends on these bounds being correct. No values are read from the desktop profile. Run `python3 -I tests/verify/provider.py check` to validate settings locally, then `tests/verify/ubuntu.sh agents` for an authorized evaluation. Never set keys in command lines, files or Actions.

The administrator-side client reserves the full context and 2,048 output tokens before each request, then accounts actual tokens at the stated upper rates. It stops if the next reservation cannot fit or a charge is uncertain. The desktop user receives no key. Each task gets a fresh synthetic session and only the restricted python tool. A/B/B/A runs two matched, previously unseen variants of all six tasks with identical instructions, model, tool and medium effort. The script allows up to 60 requests and 420 seconds per task. The evaluator holds the expected outcomes and checks the resulting state independently. A rejected operation fails the task. `reports/agents.jsonl` records only settings, variant, elapsed time, model and tool times, token counts, cost bound, calls, consecutive identical retries, errors, failure classes and success. No prompt, code or answer is published. An incomplete evaluation has no paired score.

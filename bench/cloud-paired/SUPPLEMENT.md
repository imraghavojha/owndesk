# Supporting evidence

[Main comparison](REPORT.md) · [Reproduce](README.md)

## The four-returning-desktop timeout

**Keep the original failure open.** In [49068909162](../../docs/evidence/round2/failures/49068909162-profile.txt) the four initial pastes passed on restart. The trace stopped about 4.15 s after the settled sample with a four-second color timeout. It never read the affected field. The timing fits the first warm key. The exact key, desktop and cause are unknown. There were 116 processes and 1,361.5 MiB PSS, against 130 processes and 1,504.4–1,519.6 MiB on nine comparable successful restarts in the [original review](../../docs/round2.md#unresolved-issue-on-four-returning-desktops).

[An unchanged rerun](results/51904957489/legacy.csv) of the historical suite at `e34dc63` passed one fresh and three returning four-browser traces, followed by the same counts on its own historical control `3850c0f`. The three rc.3 restarts had 130 processes and 1,570.6–1,574.7 MiB PSS. That old control is outside the T3OS comparison.

[The dedicated replay](diagnostic.py) serially opens four isolated browsers, pastes a unique odd-length marker, settles for six seconds, measures eight seconds of idle, then sends `bcdefg` with a four-desktop barrier after every key. It preserves the four-second pixel deadline at (640, 450). One cohort uses the original HTML and the other adds trusted-event counters. It checks the final field on every desktop, reads windows and accessibility and verifies a screenshot. On a miss the client probes the field, focus, visibility, computed background and pixels **before any further input**. No key is retried.

[Initial replay](results/51903835789/traces.csv) on two VMs had 12/12 returning traces per revision on rc.3 and the pin, with all 288 warm key acknowledgments and 48 exact final fields per revision. The [six-VM pacing check](results/51906434526/traces.csv) added 36/36 returning traces each for rc.3, the pin and the 40 ms change. Each revision had 864/864 warm key acknowledgments and 144/144 exact final fields. These diagnostic traces earn no task credit.

One optional instrument failed. In the last restart run all 288 pre-key foreground reads in the instrumented cohort (216 returning, 72 fresh) raised `AttributeError`. The historical first MCP call bypassed the normal display binding for this external read. The raw probe errors are retained and the foreground column is blank. End-of-sequence field checks inside MCP and the independent desktop screenshots still ran. The current script initializes the external binding for future reproductions. There was no replacement measurement.

### Deliberate misses

[Four repetitions per intervention](results/51904957489/traces.csv) spanned rc.3 and the pin on two VMs. After the paste on the first desktop, the experiment changed one condition before the quiet interval. Each intervention produced four first-key misses, 12 total. The other three desktops acknowledged that key on all 12 trials. The diagnostic stopped each sequence at the miss.

| Changed condition | Actual result on the affected desktop | Processes / Chrome | PSS range, MiB |
| --- | --- | --- | --- |
| Covered the sampled pixel without taking focus | All four fields contained the correct eight characters. The DOM color changed. The pixel stayed covered. | 130 / 48 | 1,485.5–1,491.0 |
| Selected the browser address bar | All four document fields still contained the seven-character marker. | 130 / 48 | 1,487.1–1,491.8 |
| Closed the browser window | No focused Chrome window. No readable field. Four Playwright drivers remained. | 116 / 36 | 1,348.8–1,352.0 |

Window loss is the strongest match among these controls. It removed exactly 14 processes across each controlled comparison, including 12 Chrome processes, with memory about 140 MiB lower. The historical log lacks a per-desktop tree or a field value, and absolute PSS shifts across releases. A matching aggregate cannot establish causation. On recurrence, preserve the per-display process tree and foreground state and read the field before deciding whether it is safe to act. A timeout by itself is insufficient evidence to send another key.

## SSH placement

[Two fresh loopback SSH VMs](results/51905988085/placement.csv) reversed plain and scoped order. On ordinary SSH, both the pin and the pause build failed 2/2 at `python.private` with `mcp:cgroup`. Their clients belonged to a login session scope outside the user manager's delegated subtree. Each saved the expected Mousepad file 2/2 with the wrapper below. T3OS saved 2/2 in each placement. The [local sudo-child controls](results/51904957489/placement.csv) separately failed 2/2 unscoped and passed 2/2 scoped for the pin. These targeted failures are distinct from the historical pixel timeout.

```bash
systemd-run --user --scope --quiet -- YOUR_MCP_CLIENT ARGUMENTS
```

Wrap the **client** so its MCP child inherits the right cgroup. The [OwnDesk join](../../bin/agent-desktop#L303) writes the worker PID into the service's cgroup. Membership in an ordinary login scope alone was insufficient here. This reproduces the reported symptom on disposable cloud VMs. No XPS host was accessed. Openbox was only tested in the scoped grid.

## Warm image-guided sessions

[Six matched VMs](results/51906311372/review.csv) × seven desktop sessions × eight orders per arm. Each public screenshot tool returned real PNG frames. The deterministic reader checked the active step, read a stock badge and located whichever button represented the correct action as the buttons changed places. Each step required trusted input, a trusted click, an exact, independently checked POST and the next visible state. The verifier can re-read the first widget crop per arm per VM. It checks all 1,008 decision hashes. Three T3OS steps required a second read-only frame. No input was repeated.

| Arm | Complete sessions | Exact decisions | Session p50 / p95 s | Steps 2–8 p50 / p95 ms | Sessions/h |
| --- | --- | --- | --- | --- | --- |
| OwnDesk | 42/42 | 336/336 | 7.12 / 11.25 | 361 / 610 | 1,260 |
| T3OS | 42/42 | 336/336 | 5.26 / 13.78 | 366 / 545 | 1,761 |
| OwnDesk 40 ms | 42/42 | 336/336 | 6.38 / 9.93 | 320 / 591 | 1,604 |

These results reflect a known screen layout and colors. A model's ability to discover the rule or interpret an unfamiliar screen was never tested. This run preceded the Openbox comparison.

## Measurement exceptions and checks

* The original Openbox run's [seed 17202](raw/51906806551/17202-box.jsonl.gz) reported `duplicate-download` in a width-four form. It recorded one HTTP request, a zero directory count and matching expected and observed CSV bytes. The directory scan preceded the file read. The same sequence failed a controlled test when a file arrived between those operations. [2b613bc](https://github.com/imraghavojha/owndesk/commit/2b613bc4133b08ee4001c9904751314ed5e448cf) observes the payload before counting and still rejects an extra matching file. It applied to **all three arms** in the switcher run. The older ambiguous result remains uncredited.
* The pause rerun had [one clock flag](results/51905742806/clock-flags.csv). T3OS enrollment on seed 17212, width four, job zero recorded 0.108 ms to admission, 2,362.166 ms in service and 2,365.163 ms to finish. Separate monotonic reads left a 2.889 ms gap. All phases were in order, the POST hash matched and the 2,729.148 ms batch clock covered all four completions. The original offline check treated any gap of 2 ms as impossible. The verifier now enforces time ordering and records discrepancies of at least 2 ms separately. No elapsed time or outcome was overwritten. Enrollment is outside the primary submission clock.
* During the pause rerun, T3OS had 35 primary editor launch timeouts with Mousepad in front but a missing ticket title. These concentrated on seeds 17205 (23) and 17206 (12). Its primary rate was lower than on the original eight VMs. The same T3OS code ran in both. Timing, scheduling and application state can differ. The available foreground flags do not identify a particular dialog or explain the cause. See [all errors](results/51905742806/failures.csv) and [batch order](results/51905742806/inventory.csv).
* [Smoke](raw/51903245389) saved the OwnDesk file and failed once on T3OS at private display acquisition. The next harness explicitly initialized the disposable user manager environment, D-Bus socket and nested service preflight. The initial cause was not isolated.
* [Pilot](results/51903623004/summary.csv) had 42/42 OwnDesk and 40/42 T3OS primary jobs. T3OS missed a clipboard transfer and an editor focus check. Before the baseline, the decoy filename changed so the target title could not match a substring in it. The pilot remains separate.
* [Installed GUI regression](https://github.com/imraghavojha/owndesk/actions/runs/51905226618) at `67b666c` passed the project’s form, calculator, Unicode, multi-app, recovery and office cases, seed 17. [Raw events](results/installed/gui-51905226618.json) are independent of the paired rates.
* [Xvfb component check](results/component) used Tk and the actual worker import path, without an MCP front or a full desktop. On the pin, the median four-action sequence for nonrepeated digits took 404.5 ms at 100 ms and 164.3 ms at 40 ms. Repeated digits still incurred about 150 ms more. Each setting delivered one save in 10/10 trials on each build. The local headless browser checks only validated fixtures. None of these component checks contributes completed jobs.

### Stock Openbox timing check

A [separate local component run](results/component/focus-stock.jsonl) used stock Openbox 3.6.1, Xvfb, Mousepad 0.6.3 and the worker’s PyAutoGUI 0.9.54 on Debian 13. It opened two fresh editor processes per attempt and observed the foreground title for at most one second. With no initial delay, the 40 ms and 100 ms post-action pauses each switched 8/8. A 25 ms interval between key events at 40 ms also switched 8/8. A 250 ms delay before the chord at 40 ms switched 7/8, leaving the decoy active once. This small component check does not explain the installed failure or test the final change. It lacks the full session, Xvnc, MCP transport and matched VM limits. The JSONL retains all 32 attempts and omits one unrelated D-Bus startup line.

For the component checks, use an isolated test user with a Python 3.12 venv, Tk, Xvfb, xauth, scrot and `mcp/requirements.txt` installed. Run from `bench/cloud-paired` on the source branch.

```bash
set -eu
for rev in 78da6b0 67b666c; do
    root=$(mktemp -d)
    git show "$rev:mcp/worker.py" > "$root/worker.py"
    HOME="$root" PAIRED_TEST_XVFB=yes xvfb-run -a python3 -B component.py "$root/worker.py"
done
# The stock focus check also needs Openbox, wmctrl, xdotool, dbus-run-session and Mousepad.
root=$(mktemp -d)
touch "$root/.paired-disposable"
mkdir -m 700 "$root/run"
env -i HOME="$root" USER="$(id -un)" PATH="$PATH" LANG=C.UTF-8 XDG_RUNTIME_DIR="$root/run" \
    XDG_CONFIG_HOME="$root/.config" XDG_CURRENT_DESKTOP=Openbox XDG_SESSION_DESKTOP=openbox \
    XDG_SESSION_TYPE=x11 DESKTOP_SESSION=openbox PAIRED_TEST_XVFB=yes \
    xvfb-run -a -s '-screen 0 1280x800x24 -nolisten tcp' dbus-run-session -- \
    python3 -B focus_component.py ../../mcp/worker.py
```

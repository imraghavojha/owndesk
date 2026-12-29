# Same-guest desktop replay

These are scripted calls to each installed MCP server, one private desktop at a time. The metric is elapsed time from launching the MCP process to receiving three correct values. A valid screenshot is also required to pass. It is timed separately. Lower is better. Each row is an attempt, including failures. Different experiments use different loads and must be compared **within** a table.

The [Ubuntu 26.04 replay with T3 OS 0.0.8](https://github.com/imraghavojha/owndesk/tree/fc7366b991716be31d6a1f4b3cf87f1d209945f6/replay) includes the original clipboard workflow, current keyboard helpers and a one-second delay control. The current driver launches OwnDesk through `agent-desktop mcp` and uses `type_text` and `key`. For fresh T3 OS trials it omits the thread key so disconnect releases the desktop.

## Earlier shipped stacks

Six alternating pairs per task in [repeated.jsonl](results/repeated.jsonl). Medians include successful attempts only. The last column only counts pairs in which both products succeeded.

| Task | OwnDesk 78da6b0 | T3OS 0.0.6 | T3OS finished first |
|---|---:|---:|---:|
| Native Tk form | 5.42 s · 6/6 | 1.52 s · 6/6 | 6/6 |
| Chrome form | 10.61 s · 4/6 | 5.28 s · 3/6 | 3/3 |

The native result is the clearest gap. The median first confirmed value took 4.50 s on OwnDesk and 0.87 s on T3OS. The median initial calls took 3.09 s and 0.27 s. Those calls request different work. The end-to-end acknowledgment is the stronger comparison.

The server never received the focus event in two Chrome attempts per product. A timeout here cannot distinguish a launch stall, a focus problem or a missed event. T3OS also submitted `o42` for `hello42` once. There is too little evidence to rank browser reliability. At stock geometry the OwnDesk screenshot had 21% fewer pixels (1280×800 versus 1440×900).

## OwnDesk window manager experiment

[Four initial pairs](results/variant.jsonl) plus [two confirmation pairs](results/final.jsonl) per workload. The confirmation change publishes the session type before starting private D-Bus and matches the Openbox name under the C locale. Both runs use 1280×800. The clipboard helper was identical across these comparisons.

| Task | XFCE | Openbox | Openbox finished first | Median paired time reduction |
|---|---:|---:|---:|---:|
| Native Tk form | 5.26 s · 6/6 | 3.51 s · 6/6 | 6/6 | 33% |
| Chrome form | 8.98 s · 6/6 | 6.86 s · 6/6 | 4/6 | 21% |

The native benefit repeats. Browser gains vary more. The paired reduction uses the median of individual time ratios, so it can differ from the ratio of the two column medians. The desktop still needs to start X, D-Bus, the accessibility bridge and the application launcher. Clipboard transfer, verification and application launch costs remain.

## Openbox against T3OS at the same size

The [equal-size run](results/matched.jsonl) uses 1440×900 for both stacks. In this file `owndesk` means the Openbox candidate with the two geometry constants changed for the experiment. Stock resolution is unchanged.

| Task | OwnDesk Openbox | T3OS | T3OS finished first |
|---|---:|---:|---:|
| Native Tk form | 3.51 s · 6/6 | 1.66 s · 6/6 | 6/6 |
| Chrome form | 8.57 s · 5/6 | 3.10 s · 4/6 | 3/3 |

One focus timeout occurred per stack. T3OS received `llo42` once. OwnDesk returned native screenshots sooner in 6/6 pairs and Chrome screenshots sooner in 1/3 pairs. Screenshot time alone cannot predict task latency.

## Do clicks reach Chrome?

The [click probe](results/clicks.jsonl) sends a physical pointer click through each MCP API at (640, 400) on a full-viewport button. The loopback server expects 12 consecutive trusted left-click events per trial. The page signals readiness after two animation frames. The probe stops on the first unconfirmed click. These are agent-generated X11 actions. They do not exercise remote viewing or human input.

| Start condition | OwnDesk XFCE | T3OS | Median click to HTTP acknowledgment on received events |
|---|---:|---:|---|
| Immediately after ready | 4/4 runs, 48 of 48 sent | 1/4 runs, 12 of 15 sent | 67 ms OwnDesk, 12 ms T3OS |
| [One second later](results/settled.jsonl) | 4/4 runs, 48 of 48 sent | 4/4 runs, 48 of 48 sent | 92 ms OwnDesk, 19 ms T3OS |

Three T3OS runs timed out on the first click. The remaining 33 planned clicks in those runs were never sent. None failed in the delayed check. The two rounds happened at different times with different host load. Readiness is a plausible factor. A fixed sleep would impose a cost on every task. Check the intended window and the resulting application state before proceeding, especially on the first action. Do not repeat a submission blindly.

In a separate OwnDesk smoke test, the Playwright import succeeded but `browser()` failed because the bundled Node driver could not load `libatomic.so.1`. Installing Ubuntu's `libatomic1` fixed this on the minimal guest. Both session types then passed application and service checks, a Playwright button click, Unicode paste and shutdown. The new installer runs the driver before activation.

## Method and limits

* One Ubuntu 24.04.5 KVM guest on a shared Dell XPS with 2 virtual CPUs, 2 GiB guest RAM, no guest swap, virtio storage with cache disabled, TigerVNC 1.13.1 and Chrome 158.0.8127.36. The shared host experienced substantial I/O contention. These timings describe that system during the run.
* OwnDesk installed build 4d331a7 has the source tree of [78da6b0](https://github.com/imraghavojha/owndesk/tree/78da6b070d661f483a5c88e9487ad74b8fea357c). T3OS used the [808d723 desktop components](https://github.com/pingdotgg/t3os/tree/808d72338a3f6459b57f8f6be5b9ac6f38ce233f/stick/root). The main T3OS display, panel and space service and OwnDesk's reaper were already running. This excludes host installation, boot, idle infrastructure cost and machine policies.
* Different random thread IDs for every attempt. The guest and filesystem cache stay warm. Each stack uses its native interface. OwnDesk calls `windows()`, `launch()`, `paste_text()` and a PyAutoGUI Return. T3OS calls `screen_info`, `launch` or `open_url`, `type_text` and `key`. This includes MCP setup and tool overhead. No human intervention or model inference in the timed section.
* An independent Tk callback writes submitted values to a file. The HTTP fixture sends focus and submissions to a loopback server. Both require the exact strings `hello42`, `café`, `open report 12345` in order. No retries. The clock includes any remaining tool latency after an acknowledgment. Focus deadlines after launch are 15 s native and 35 s web, with 5 s after each submit call for acknowledgment. The screenshot check verifies a PNG signature and records geometry. It does not grade visual correctness.
* The [plain SSH pilot](results/pilot.jsonl) failed on OwnDesk twice because the caller could not join the desktop cgroup. T3OS succeeded twice. The [scoped pilot](results/scoped.jsonl) succeeded on both. Both pilots used 3200 MiB RAM and are excluded from the tables.
* No claim about model reasoning, tokens, paid services, real logins, production reliability, concurrent agents, remote clicks or p95. Single-host tests with six pairs cannot resolve those questions.

## Reproduce the earlier runs

Use a **disposable VM account** with no real browser state, projects, or other sessions. The comparison temporarily changes user units and creates profiles. Discard the entire guest when finished.

1. Prepare a systemd user manager with lingering, Python 3 and Tk, X11 tools, both desktops, Chrome, and the two versions above. Install OwnDesk under `~/.local/lib/owndesk/current` with its MCP environment, units and reaper. The original test transferred the installed runtime and virtual environment into the clean VM and rebased unit paths to the test account.
2. From the pinned T3OS root, install the desktop tools `/usr/local/bin/{t3os-space,google-chrome}`, libraries in `/usr/local/lib/t3os`, matching assets, themes, fonts, XDG settings and systemd user units. Generate the Openbox config with the sed block from `t3os-desktop-setup`. Use a throwaway VNC password and a private VM network. Provide `Xvnc` via Xtigervnc and `magick` via ImageMagick 6 convert where needed. Start `t3os-spaced` and `t3os-panel`. Check that `t3os-space list` has no private sessions.
3. Copy the [original replay.py](https://github.com/imraghavojha/owndesk/blob/9e349cef5a634f441536c880487ec23acfde1ede/bench/paired/replay.py), [fixture.py](fixture.py), [matched.sh](matched.sh) and [summary.py](summary.py) to the account's home. Run the first comparison before applying the candidate. Then install the changed `lib/session` and `lib/common.sh` in this guest and run the remaining commands.

```bash
cd "$HOME"
touch .paired-disposable
systemd-run --user --scope --quiet python3 replay.py --batches 6 > repeated.jsonl
python3 summary.py repeated.jsonl
systemd-run --user --scope --quiet python3 replay.py --app click --batches 4 > clicks.jsonl
systemd-run --user --scope --quiet python3 replay.py --app click --batches 4 --settle-ms 1000 > settled.jsonl

# With the Openbox candidate installed
systemd-run --user --scope --quiet python3 replay.py --batches 6 --compare-sessions > sessions.jsonl
python3 summary.py sessions.jsonl
bash matched.sh 6 > matched.jsonl
python3 summary.py matched.jsonl
```

To check the published results without a VM, run `python3 bench/paired/summary.py bench/paired/results/repeated.jsonl` and separately `python3 bench/paired/summary.py bench/paired/results/{variant,final}.jsonl` from the checkout.

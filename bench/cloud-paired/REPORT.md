# Unattended OwnDesk vs T3OS

**The final Openbox build completed 252/252 jobs and delivered the most correct jobs per hour on all six VMs.** Its rate rose 51.8% over pinned OwnDesk and 30.1% over T3OS. Including desktop teardown, the gains were 45.3% and 36.4%. The [paired 95% bootstrap intervals](results/51908779387/effects.csv) for the primary gains were +41.3% to +62.0% and +11.5% to +53.4%. Six VMs give limited precision. XFCE remains the default.

[Raw files and replication](README.md) · [All widths, CPU, memory and failures](results/DETAILS.md) · [Matched Alt+Tab outcomes](results/focus-pairs.csv) · [Restarts, SSH and visual tasks](SUPPLEMENT.md)

## Paired results

These **deterministic MCP replays** exercised [OwnDesk 78da6b0](https://github.com/imraghavojha/owndesk/tree/78da6b070d661f483a5c88e9487ad74b8fea357c) and [T3OS v0.0.6](https://github.com/pingdotgg/t3os/tree/808d72338a3f6459b57f8f6be5b9ac6f38ce233f) desktop services on Ubuntu 24.04. The comparison excludes the full T3OS 26.04 image. No authorized model access was available, so there are no live trials or token counts. Only verified files and transactions earned credit.

Each fresh VM ran every arm in randomized, balanced order on the same two guest cores with 6 GiB, zero swap and Chrome 158.0.8127.88. Each arm had 42 primary jobs per VM across 1, 2 and 4 private desktops. The first two rounds used eight and twelve VMs respectively. Both Openbox rounds used seeds 17201–17206 in all six permutations on separate VM allocations. Compare rates **within each round**.

Times are **p50 / p95 seconds among reached endpoints** from submission to first verified effect and to completion. Correct/h divides successes by total batch hours, including failed attempts. Turnover/h adds teardown. CPU s/job divides active core seconds by successes. [All-submission percentiles](results/DETAILS.md) rank missed endpoints last.

| Round | Build | Inputs | Correct | Input s | Done s | Correct/h | Turnover/h | CPU s/job |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Pins | OwnDesk | 336 | 336/336 | 2.42 / 5.14 | 3.04 / 6.06 | 2,856 | 2,511 | 1.80 |
| Pins | T3OS | 318 | 313/336 | 1.09 / 2.73 | 1.38 / 3.59 | 3,304 | 2,710 | 1.22 |
| Pause | OwnDesk | 504 | 504/504 | 2.80 / 5.82 | 3.39 / 6.87 | 2,617 | 2,297 | 2.05 |
| Pause | T3OS | 435 | 412/504 | 1.26 / 2.99 | 1.62 / 3.76 | 1,675 | 1,509 | 1.72 |
| Pause | 40 ms | 504 | 504/504 | 2.72 / 5.39 | 3.14 / 6.09 | 2,908 | 2,512 | 2.04 |
| Openbox | OwnDesk | 252 | 252/252 | 2.79 / 5.61 | 3.41 / 6.44 | 2,616 | 2,285 | 2.08 |
| Openbox | T3OS | 228 | 217/252 | 1.27 / 2.99 | 1.68 / 3.86 | 1,953 | 1,660 | 1.57 |
| Openbox | Openbox + 40 ms | 210 | 207/252 | 1.74 / 3.99 | 2.17 / 4.73 | 1,641 | 1,491 | 1.91 |
| Switcher | OwnDesk | 252 | 252/252 | 2.56 / 5.16 | 3.12 / 5.92 | 2,810 | 2,466 | 1.84 |
| Switcher | T3OS | 238 | 234/252 | 1.14 / 2.60 | 1.43 / 3.39 | 3,279 | 2,627 | 1.26 |
| Switcher | Final Openbox | 252 | 252/252 | 1.60 / 3.45 | 1.97 / 3.99 | 4,266 | 3,584 | 1.24 |

## What changed

* **Pins.** T3OS finished first on 311/313 common successes. OwnDesk finished 23 more jobs but delivered 13.6% fewer per hour. Median time to a private screen was 1.41 s versus 0.21 s. OwnDesk service activation alone took 1.14 s.
* **Worker pacing.** [67b666c](https://github.com/imraghavojha/owndesk/commit/67b666c8de2ba92184d0ef43bc3c90fb1390f3c9) cut PyAutoGUI’s default pause from 100 to 40 ms. Median native append/save fell from 425 to 187 ms. Throughput rose 11.1% over the pin and turnover rose 9.3%. Both passed 504/504.
* **First Openbox build.** [9d218e0](https://github.com/imraghavojha/owndesk/commit/9d218e0f0bc37d7bd7f9b2271c116b308f834033) cut activation from 1.19 to 0.34 s. The decoy editor had focus at timeout in 42/42 Unicode jobs. Those batches used 240 of 454 seconds. Two recovery saves failed. A directory scan counted zero immediately before the grader read one correct CSV. All 45 failures stand. [2b613bc](https://github.com/imraghavojha/owndesk/commit/2b613bc4133b08ee4001c9904751314ed5e448cf) moved the count after the read for all three arms in the last round.
* **Final switcher.** [aa977b4](https://github.com/imraghavojha/owndesk/commit/aa977b449ae7e1b24a9d75cc0617f19539c967a8) made both switch directions noninteractive in all 378 inspected runtime configurations. All 42 tickets passed both forward Alt+Tab transitions, multilingual saves and decoy checks. The reverse shortcut was untested. Median paired time to verified input fell 41.9% on native jobs and 27.2% on Chrome forms versus the pin.

## Where the advantage changes

T3OS finished sooner on 190/234 common successes in the [last round](results/51908779387/common.csv). It led at one desktop before teardown and on the native queue. All three completed 126/126 queued jobs. T3OS delivered 10,605/h, final Openbox 5,845/h and pinned OwnDesk 3,301/h. With four bare desktops, median PSS was 213, 145 and 291 MiB respectively.

All [18 primary misses](results/51908779387/failures.csv) were on T3OS at widths two and four. Eight return visits missed the member field and one enrollment failed. Three forms missed input, three recovery files differed, two focus checks failed and one copy failed. One more download failed in the separate tools test. Both OwnDesk arms confirmed all 42 second transactions. No cookie alone earned credit.

Plain SSH failed on both tested VMs for the pin and pacing build. Scope the client with `systemd-run --user --scope`. The historical four-browser timeout remains open. All 132 unperturbed restarts in the [dedicated replay](SUPPLEMENT.md) passed. A separate foreground probe failed 288 times across fresh and returning sessions. Closing a browser reproduced the 14-process drop and timeout. Covering a pixel gave the same timeout with correct input. The historical log cannot distinguish the cause.

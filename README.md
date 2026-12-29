# OwnDesk and T3 OS desktop measurements

These development runs compare the Openbox profile of OwnDesk with the [T3 OS 0.0.8 desktop](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78). Each run uses four fresh Ubuntu hosts. Each host runs both systems, in balanced order, with the same Chrome binary and a two-CPU limit. The result covers agent desktops only. It says nothing about model latency, boot time or a complete T3 OS installation.

## Ubuntu 24.04, input at focus

| Run | OwnDesk commit | Correct jobs, OwnDesk / T3 OS | Successful pairs | Time ratio | With stop | CPU | PSS | Decision |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [52435740432](52435740432) | [122e6aa](https://github.com/imraghavojha/owndesk/commit/122e6aaabbbeca3c82a0c9cbd92092987dfb23ed) | 168 / 154 | 154 | 0.940 | 1.035 | 1.162 | 0.856 | Starting point |
| [52438867295](52438867295) | [15b5b05](https://github.com/imraghavojha/owndesk/commit/15b5b0575ba1bb546ff0ffe53eb1a5b94412e447) | 168 / 155 | 155 | 0.900 | 0.964 | 1.106 | 0.853 | Rejected after installed X lock and profile checks |
| [52441260254](52441260254) | [a9ee319](https://github.com/imraghavojha/owndesk/commit/a9ee31956836bd8325830467d85f1f6b796c338d) | 163 / 122 | 119 | 0.970 | 1.032 | 1.137 | 0.882 | Reverted Chrome rendering and window changes |
| [52443813142](52443813142) | [a58e084](https://github.com/imraghavojha/owndesk/commit/a58e0847bc859f5c1f523aee2528f11d9fcef0cc) | 167 / 162 | 161 | 0.875 | 0.979 | 1.100 | 0.853 | One missed clipboard transfer at width four |
| [52447995214](52447995214) | [ed711e7](https://github.com/imraghavojha/owndesk/commit/ed711e77c414bc04bdb52f294c6a62980154184f) | 168 / 144 | 144 | 0.862 | 0.991 | 1.085 | 0.930 | Keep the smaller install. Drop early Playwright import due to idle cost. |
| [52453149018](52453149018) | [5c5d06c](https://github.com/imraghavojha/owndesk/commit/5c5d06c6db397c92c16bc8dc000547ddcfd57e22) | 168 / 141 | 141 | 0.914 | 0.988 | 1.114 | 0.878 | Scroll and drop passed. Reconnect and browser startup still need work. |
| [52456468124](52456468124) | [aa0061f](https://github.com/imraghavojha/owndesk/commit/aa0061ff8fb783ea03965cc2fc25efcc40d38d8a) | 165 / 153 | 150 | 0.885 | 0.972 | 1.093 | 0.868 | Two CSV downloads and one copy missed at width four |
| [52460425441](52460425441) | [f446d6a](https://github.com/imraghavojha/owndesk/commit/f446d6a35e34c2e31350c734593ac02a94edccc5) | 168 / 139 | 139 | 0.864 | 0.980 | 1.066 | 0.865 | All six edits verified on four hosts. Browser start and resume still behind. |

Each system attempts 168 primary jobs per run. The table shows the median of per-host median ratios, OwnDesk divided by T3 OS. Smaller is better. Time compares the same correct jobs. The other ratios use complete successful batches with both measurements. PSS is whole-user proportional memory, sampled on a subset of batches. The trials use different hosts and inputs across rows. Compare systems within a row. The table alone cannot establish the effect of an individual change.

The target is at most 0.80 for time, CPU and errors on every workload and width, including cleanup where measured. It also requires lower measured PSS and fewer installed component bytes on every host. Zero observed errors on both sides is a tie. No run has met the target. The first two runs lack component measurements. All scores were replayed with the stronger CPU and installation checks from aa8133c. Original runner records are unchanged. The per-run score includes counts, timing ratios and correct jobs per hour. Failed attempts consume time in throughput calculations. Runs from 52441260254 onward add continuous orders, screenshot clicks and reconnects.

OwnDesk uses 1280×800 and T3 OS uses 1440×900. The extra tools probe uses Playwright on OwnDesk and keyboard input on T3 OS. In run 52443813142 the private release footprint was 197,344,357 bytes for OwnDesk including a Python environment and Node, and 338,413 bytes for T3 OS desktop files. In 52447995214 all four hosts had a suitable system Node and the OwnDesk release measured 46,839,614 bytes. In 52453149018 all four hosted releases used system Node 22.23.5 and measured 42,294,095 bytes after stripping native debug symbols. Shared system packages and Chrome are excluded. The [method](https://github.com/imraghavojha/owndesk/tree/9c60fb9fc05c0b140796363ac38c2a91efabfb14/bench/cloud-paired) describes the workloads and limits.

In 52453149018 the new scroll-and-drop workflow passed on both systems on all four hosts. Its total time ratio was 0.721, with 0.181 for scrolling and 0.600 for dragging through delivery. The screenshot clicks workflow took 0.637 overall but 1.185 to reconnect. Five orders took 0.826 overall and 0.697 for repeats on the three hosts where both completed the workflow. T3 OS missed the first field of the fourth order on seed 29601. Each system attempted four admission tests. OwnDesk passed all four, and T3 OS missed editor focus on seed 29604. The accuracy counts in the table cover the six-task mix only.

In 52456468124 both systems passed admission and all scroll, drop and screenshot-click trials. The private release measured 42,295,467 bytes. The three missed primary jobs all occurred in Chrome with four active desktops. Both form submissions contained exactly the requested data, and neither issued the download request. A separate continuous order sequence missed a download on OwnDesk. Three T3 OS continuous order sequences failed.

In 52460425441 OwnDesk finished all four continuous workflows on each host and all admission checks. T3 OS missed editor focus in one six-save run and one admission check. On the three hosts where both systems completed all six saves, the elapsed ratio was 0.260 and the repeat-edit ratio was 0.103. The screenshot-click workflow took 0.634 times as long, but resuming the same session took 1.245 times as long. The private release measured 42,295,981 bytes. All four jobs reported failures in the T3 OS arm. The archive includes every attempt.

## Ubuntu 26.04, input at focus

| Run | OwnDesk commit | Correct jobs, OwnDesk / T3 OS | Successful pairs | Time ratio | With stop | CPU | PSS | Decision |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [52463194074](52463194074) | [44946b0](https://github.com/imraghavojha/owndesk/commit/44946b0d06576a67eadb1887bb16202ee79bcabb) | 167 / 117 | 117 | 0.908 | 1.065 | 1.105 | 0.896 | All four OwnDesk editor launch probes failed. |
| [52469074555](52469074555) | [9c60fb9](https://github.com/imraghavojha/owndesk/commit/9c60fb9fc05c0b140796363ac38c2a91efabfb14) | 168 / 120 | 120 | 0.941 | 1.003 | 1.067 | 0.895 | All four editor checks passed. The full registered command is now timed. |
| [52477084578](52477084578) | [f3bfa69](https://github.com/imraghavojha/owndesk/commit/f3bfa695a9f2cdaeeb4fb55a71bc8227ce0258a1) | 167 / 121 | 120 | 0.885 | 1.018 | 1.071 | 0.897 | One missing download with four desktops. All 16 continuous workflows passed. |

In 52463194074 OwnDesk missed one form at width four. The check that launches a separate Tk editor failed on every host, before the final acceptance checks could run. These failures are outside the 168 primary jobs. The scorer at `3fadeb3` reports the incomplete probes as acceptance failures. All 16 continuous OwnDesk workflows and all four admission checks passed. The component sizes were 41,617,300 bytes for OwnDesk and 338,413 for T3 OS. No aggregate combines operating system versions.

In 52469074555 OwnDesk passed every primary job, all 168 other trials, all 16 continuous workflows and all four admission tests. T3 OS had 48 primary misses, 25 other misses, two continuous order failures and no admission failures. Including time spent on failed trials, the primary mix yielded 4,265 correct jobs per hour on OwnDesk and 1,548 on T3 OS. This 2.76× throughput ratio includes the difference in success rates. It does not imply a 2.76× improvement in individual task latency. OwnDesk occupied 41,619,097 bytes against 338,413 bytes of T3 OS desktop files.

In 52469074555, the adapter launches the registered `agent-desktop mcp` command. Earlier versions started OwnDesk's `mcp/server.py` directly. T3 OS uses its registered Python command throughout. For all 323 trial pairs with recorded discovery on both sides, the ratio of time to list the tools (`connect_ms`) was 0.702. The ratio through the first screen response (`screen_ms`, including connection) was 1.388. For each stage, match by seed, task, width and index whenever both sides reached it, even when a later action failed. Take the median of ratios on each host and then the median of the four hosts. Trial rows with failed enrollment skip the return visit and have no connection time.

In 52477084578 OwnDesk missed one CSV at width four on seed 30003. The form reached the correct receipt, but the server received no download request. OwnDesk passed all 168 additional trials. T3 OS missed 47 primary and 20 additional trials. Across all primary attempts, including time spent on failures, the two systems delivered 4,316 and 1,537 correct jobs per hour respectively. The 2.81× throughput ratio includes the difference in errors. On matched successes, the median elapsed time ratio was 0.885 and time through cleanup was 1.018. OwnDesk occupied 41,619,707 bytes against 338,413 bytes for T3 OS desktop files.

## Ubuntu 26.04, input after visible content

The focus test can send a keystroke after the visible tab reports focus and before Chrome has painted it. In this separate series both desktops also wait for the first contentful paint on the order, copy and return-visit pages. The wait counts towards task time. No failed input is replayed. Each arm records its selected readiness condition. Interpret each row within its own protocol.

| Run | OwnDesk commit | Correct jobs, OwnDesk / T3 OS | Successful pairs | Time ratio | With stop | CPU | PSS | Decision |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [52482576750](52482576750) | [88e277a](https://github.com/imraghavojha/owndesk/commit/88e277a54e9841da7adcff71638db5ecc294f00b) | 168 / 167 | 167 | 0.949 | 1.042 | 1.075 | 0.892 | Same product and inputs as 52477084578 with web input after first contentful paint. |
| [52492820789](52492820789) | [e5c7da0](https://github.com/imraghavojha/owndesk/commit/e5c7da052f120a384c33268a23e2f21f0e8fe77e) | 168 / 159 | 159 | 0.925 | 1.059 | 1.079 | 0.884 | New inputs after changing paste pacing. Still misses target. |
| [52496362364](52496362364) | [9ffa381](https://github.com/imraghavojha/owndesk/commit/9ffa38103bd16824b4d52b63963a891579c186dc) | 168 / 163 | 163 | 0.888 | 0.974 | 1.061 | 0.884 | Reconnect and editor changes. Repeated edits and Unicode pass their gates. |
| [52504404564](52504404564) | [a1e596b](https://github.com/imraghavojha/owndesk/commit/a1e596b98ec39dca3604cdae6f059442db25e0f9) | 168 / 122 | 122 | 0.960 | 1.028 | 1.077 | 0.884 | Four fresh hosts. Most misses came from two hosts after losing editor focus. |

In 52482576750 all 168 additional trials, 16 continuous workflows and four admission tests passed on both systems. The only primary miss was T3 OS losing editor focus at width four on seed 30003. The observed rates were 5,097 and 4,507 correct jobs per hour, a 13.1% lead. In the earlier focus run the lead was 2.81×. These rounds used the same seeds and different fresh hosts. Their difference shows why the result depends on when input starts. It does not isolate the exact effect of paint timing.

For six consecutive edits, OwnDesk took 0.581 times as long overall and 0.152 times as long after the first save. For five web orders the ratios were 0.927 and 0.793. Scroll and drop took 0.779 overall. The screenshot and click workflow took 0.652 overall, but its reconnect step took 1.583. OwnDesk's private release still occupied 41,619,707 bytes versus 338,413 bytes for the T3 OS desktop files.

In 52492820789 OwnDesk completed 168 of 168 primary tasks, 168 of 168 additional attempts, all 16 continuous workflows and four admission checks. T3 OS missed seven editor switches during Unicode entry and two browser-to-editor transfers. Its other misses were one browser input, one editing workflow and one admission check. We retained every failed run.

Successful jobs per hour were 4,499 and 2,437. Time spent waiting for failed attempts counts against throughput. The hosts and generated inputs changed between runs. On successful browser-to-editor transfers OwnDesk took 1.204 times as long as T3 OS. See [the same-build comparison with different paste delays](installed/#saving-a-browser-receipt) for the isolated change in reliability and latency.

In 52496362364 the primary workload completed 4,481 and 3,367 correct jobs per hour. T3 OS missed form input twice, a copy once and editor focus twice. It also missed one tools input and one continuous order. All OwnDesk attempts passed. Both builds passed every admission check.

The six-revision editing task took 0.314 times as long as T3 OS, used 0.797 times the CPU and 0.898 times the proportional memory. The remaining five revisions after the first save took 0.117 times as long. The four OwnDesk calls that entered the phone number took 37–44 ms each. In 52492820789 each took 477–630 ms. See [the paired editor test](installed/#repeated-letters-and-numbers) for the isolated change. Reconnecting during the visual click task was still slower than on T3 OS. The 1.62 time ratio on that step and the installed component size still miss the target.

In 52504404564 OwnDesk passed every primary, additional, continuous and admission check. T3 OS missed editor focus on 45 primary attempts and a return visit input once. The two hosts with repeated failures account for 45 of the 46 misses. A foreground probe found Mousepad without the expected file tag in its title on 41 failed primary attempts. The data does not tell us why. There were also 18 queue failures, two missed continuous edits and two failed admission checks on T3 OS.

| Seed | Correct out of 42, OwnDesk / T3 OS | Correct per hour, OwnDesk / T3 OS | Time ratio | With stop |
|---|---:|---:|---:|---:|
| 30301 | 42 / 42 | 4,561 / 3,996 | 0.875 | 0.996 |
| 30302 | 42 / 41 | 5,601 / 3,958 | 0.893 | 1.034 |
| 30303 | 42 / 21 | 4,773 / 540 | 1.027 | 1.022 |
| 30304 | 42 / 18 | 3,543 / 479 | 1.026 | 1.039 |
| All four | 168 / 122 | 4,496 / 1,253 | 0.960 | 1.028 |

Including deadlines makes throughput sensitive to a series of failed launches. On the two hosts without a cascade the rates were 5,028 and 3,977 per hour. On the other two hosts the mix of matched successes shifted toward browser work. The 3.59× overall throughput ratio is specific to this run. Across the first four paint runs, including all 16 hosts and four versions of OwnDesk, 672 and 611 primary tasks succeeded. Their median host time ratio was 0.944 and the ratio through cleanup was 1.034.

## Keyboard coverage on two more sets of hosts

[52524233465](52524233465) and [52526392274](52526392274) add GTK and Tk text-entry tasks. Both systems passed all 56 keyboard tasks per run. The six primary tasks retained their original graders. Each run had 168 correct primary jobs for OwnDesk, compared with 138 and 162 for T3 OS. Including shutdown, the time ratios were 0.968 and 1.008. These runs predate the removal of application-specific key pacing in a78933e.

## Other measurements

The [separate Tk and Chrome replay](replay/) compares first input immediately after readiness and after a one-second pause on one Ubuntu 26.04 guest. It is outside the hosted scores.

The [clean installation comparison](footprint/) records the package plan with and without XFCE and shows why the size ranking depends on which tools and fonts are shared.

The [agent comparison](model/) pairs GPT-6.3 Astra at high effort with each MCP server for 54 attempts across nine web, editor and office tasks. Its timings include model and network delays and use separate scores.

The [installed tests](installed/) cover long XFCE browser sessions, Openbox clipboard transfers, reconnects and repeated keystrokes. They compare OwnDesk builds.

## Replay a run

Each numbered directory has its original plan, unmodified synthetic evidence from each runner, a derived score and a list of missed or unmeasured targets. The run ID links to GitHub Actions at `https://github.com/imraghavojha/owndesk/actions/runs/RUN_ID`. A red workflow can mean a task failed on either system. Keep the failures when interpreting the scores.

From a checkout of the [scorer](https://github.com/imraghavojha/owndesk/blob/88e277a54e9841da7adcff71638db5ecc294f00b/bench/cloud-paired/score.py) at `88e277a`, run the following commands. The final command exits nonzero if any target is missed or unmeasured.

```sh
git fetch origin evidence/t3os-v0.0.8
archive=$(mktemp -d)
git archive FETCH_HEAD | tar -x -C "$archive"
(cd "$archive" && sha256sum --quiet -c SHA256SUMS)
python3 -B bench/cloud-paired/score.py "$archive/52482576750" --require 0.8
```

# Paired desktop protocol

This measures automated execution on private desktops with deterministic, prewritten MCP clients. The harness knows what to do, when it is safe to continue and the expected outcome. It does not measure planning, interpretation of an unfamiliar screen or human assistance. There is no score for an open viewer, a saved session or a successful launch.

## Primary comparison

Use six jobs with equal weight in the submitted mix at each width. Each VM runs a shuffled grid at widths 1, 2 and 4, with concurrent submissions within a cell. Both arms get the same ticket fields, reference files, initial app state, grid order and clock budget. Each cold job starts a new stdio process, negotiates MCP, obtains a private display and uses the product's regular desktop tools. The driver reads foreground titles, files, clipboard and server events externally. All input is through MCP. Exact independent evidence is required.

| Task | First verified input | Completed outcome |
|---|---|---|
| native | Saved product code in Mousepad | Saved product and quantity on separate lines |
| form | Focused Chrome form reports the exact product from trusted input | Correct single POST, receipt page and exactly one named CSV on disk with the expected bytes |
| mixed | Copied visible receipt matches the X clipboard | Correct complete receipt saved in Mousepad |
| unicode | Correct multilingual first line saved after switching away from a second editor | Correct multiline document and preserved other file |
| recovery | Saved draft | After a targeted SIGKILL of that editor, reopen the saved draft and append the correct line once |
| visit | Correct first field in the reopened browser | After enrollment and full desktop teardown, confirm a second transaction. A missing synthetic cookie requires one extra member field. A crossed profile fails. |

The enrollment phase is recorded as `return`, and is not a second scored task. The visit clock starts at resubmission, including desktop startup. Failure to enroll precludes a successful visit. Terminal newlines supplied by the editor are normalized once. All remaining bytes are matched exactly. Both products use their normal Chrome profiles and flags with the same Chrome binary. Each gets the same two guest CPU IDs with distinct core IDs, 200% quota, 6 GiB account limit and zero swap allowance. Product-specific lower sublimits remain intact. Scope the replay client under the user manager. Start the service infrastructure before measuring, including T3OS's persistent main screen. There is no desktop preallocation.

## Secondary comparisons

* **Tools** repeats the form workflow using OwnDesk's public Playwright helper and T3OS's public desktop tools. It is tabulated separately. The primary comparison uses keyboard commands on both stacks.
* **Queue** sends three jobs per slot at once through the same work-conserving FIFO worker pool at each width. Each job has its own desktop. Include all releases in the queue throughput denominator. Report queue delay separately. An additional unscored probe exercises product admission while holding two clients and freeing one after a second. OwnDesk exposes a configurable cap and a CLI wait. The T3OS private space daemon has a fixed cap of 40.
* **Idle** holds bare connected desktops and also holds the real form results open. After four seconds of settling, measure eight seconds with no client work, sampling PSS outside that interval. Idle is not a completed job.
* **Diagnostic** reproduces the historical four-browser check independently, with the same first code, six keys, four-second pixel deadline and an immediate field probe on a miss. The instrumented cohort adds trusted-event counters. This does not contribute tasks/hour.

## Analysis commitments

The independent unit for arm order and uncertainty is a disposable VM. Randomize within balanced permutations of arms. Use adjacent arm runs on the same hardware, with distinct new accounts. Do not compare raw times across unmatched machines. Record every failure including setup, incomplete groups, missing observations and cleanup separately. Keep pilots and component checks out of confirmatory estimates. Never replay a failed input to rescue its score.

Use nearest-rank p50 and p95. Count elapsed time from common submission to the first verified effect and to terminal verification. Include unsuccessful attempts in the denominator and in separate attempt durations. Show how many observations attained each endpoint. For a percentile over all jobs, an unachieved endpoint ranks beyond every success. Report conditional timings explicitly. Compute correct tasks/hour as 3,600 times verified jobs divided by the sum of measured batch wall seconds. Do not sum parallel task times. Cold batch clocks stop after all job outcomes, including failure waits. Deliberate idle, provisioning, enrollment and cleanup are outside cold submission clocks. Also report turnover including stop where measured. Aggregate fixed workloads by summing counts and elapsed times before dividing. These are short-run replay rates, not a forecast of agent productivity.

Use CPU accounting from the whole dedicated cgroup, including the client and loopback fixture. Record full-slice PSS by process role from smaps_rollup, excluding only the replay Python process from reported desktop totals. Keep the main screen, daemon, MCP processes, workers, browsers, desktop services and applications. The observer has a fixed per-user socket and no command or path protocol. Count inaccessible and disappearing processes. Distinguish these snapshots from peak memory. Collect no real profiles, authentication data or input contents. Wire bytes are not tokens.

## Additional warm visual replay

The pacing change applies to mouse clicks as well as keyboard actions. Use a separate balanced six-VM comparison with one cold browser session per desktop and eight consecutive stock decisions in that window. A single session is one task. An incomplete sequence fails and any remaining required orders stay in the denominator. Never resume it as a fresh session. Keep this comparison separate from the original grid.

The client knows the list of product codes. Each time, take a full PNG through MCP and find the current progress mark, stock badge and both decision buttons. Use only the observed badge to decide between shipping and holding. Locate the chosen button in that image, with seeded positions that can swap between orders. Read-only frames can be requested for up to four seconds until all the objects appear. Report the frame counts. No input is repeated. Require an exact trusted code, one trusted click, the independently calculated correct POST and the visible next order or completion page for each step. Charge browser startup, screenshots, perception, input and verification to the common 90 s episode budget. Store a single crop of the synthetic widget for the first width-one step per VM and arm. Do not store whole screens.

Report full episode latency and rate, all eight order outcomes and the time per successful subsequent order (steps 2–8) separately. The latter excludes first-use work and is conditional on reaching and completing that step. This rule-based reader can handle this known page only.

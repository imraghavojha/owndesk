# OwnDesk and T3 OS desktop performance

Use [the comparison lab](../bench/cloud-paired/README.md) for the protocol and [the results archive](https://github.com/imraghavojha/owndesk/tree/evidence/t3os-v0.0.8) for the raw attempts and scores. We compared Openbox on OwnDesk with the desktop tools from [T3 OS 0.0.8](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78). The measurements cover desktop tasks. They do not time the T3 Code application or a full OS installation.

## What the manager reuses

Each Openbox desktop gets its own X server, cookie, private bus, scratch directory, systemd service and lease. The [manager](../lib/pool.py) reuses one connection to systemd. It queries live unit state for each request and forks helpers into the verified service. The [worker factory](../mcp/preload.py) imports dependencies once, then forks a fresh Python process for each MCP client. The [worker](../mcp/worker.py) checks ownership, display, lease, active jobs and human takeover before using the desktop.

The manager and worker factory start on demand and exit when idle. Threads in the same Linux account share its privileges. See [operations and recovery](operations.md#openbox-manager).

## What the measurements show

In [four rounds on 16 Ubuntu 26.04 hosts](https://github.com/imraghavojha/owndesk/tree/f4f61ec1d9bad6fd8e792f8f4e2d4bc7cbb29d3f#ubuntu-2604-input-after-visible-content), both clients waited for Chrome to paint before typing. OwnDesk completed 672 of 672 jobs in the six-task mix. T3 OS completed 611. OwnDesk finished matched jobs about 6% sooner and used 11% less proportional memory. It took 3% longer through cleanup and used 8% more CPU. These rounds include several OwnDesk revisions. None met the 20% target across all workloads.

In [the last of those rounds](https://github.com/imraghavojha/owndesk/tree/f4f61ec1d9bad6fd8e792f8f4e2d4bc7cbb29d3f/52504404564), two hosts accounted for 45 of the 46 T3 OS failures. Most involved editor focus. The other two hosts delivered 5,028 and 3,977 correct jobs per hour for OwnDesk and T3 OS respectively. The large spread makes a single throughput figure misleading.

### Input timing

Here is [the first round](https://github.com/imraghavojha/owndesk/tree/193c73bc41935cca64590277b04555ac99218374/52482576750) alongside a second test of the same code with earlier input.

| Measurement | After first contentful paint | [Early input stress](https://github.com/imraghavojha/owndesk/tree/193c73bc41935cca64590277b04555ac99218374/52477084578) |
|---|---:|---:|
| Correct jobs out of 168, OwnDesk / T3 OS | 168 / 167 | 167 / 121 |
| Correct jobs per hour, OwnDesk / T3 OS | 5,097 / 4,507 | 4,316 / 1,537 |
| Time ratio on matched successes | 0.949 | 0.885 |
| Time ratio through cleanup | 1.042 | 1.018 |
| CPU ratio through cleanup | 1.075 | 1.071 |
| Proportional memory ratio | 0.892 | 0.897 |

Both runs used the same desktop code and inputs on separate sets of four hosts. The stress test typed as soon as a visible page reported focus. That can precede first paint. The large throughput gap under stress shrank to 13% when both systems waited for content. That wait counts toward the result.

Throughput includes time spent on failures. Ratios divide OwnDesk by T3 OS and use medians within and across hosts. Cleanup and memory comparisons require matched successful batches. Memory was sampled on a subset. OwnDesk ran at 1280×800 and T3 OS at 1440×900.

## Tasks run by an agent

In the [agent trials](https://github.com/imraghavojha/owndesk/tree/dd85cdf452a6016afe06f999d777b704abbba446/model), GPT-6.3 Astra at high effort passed all 27 attempts on each desktop. Each agent chose its own actions and tools. OwnDesk supplied Playwright and accessibility reads. The T3 OS agent used desktop controls. One guest ran three pairs per task, alternating the order.

| Tasks | Median seconds, OwnDesk / T3 OS | Desktop calls, OwnDesk / T3 OS |
|---|---:|---:|
| Web applications, reports and dashboards | 45.54 / 130.66 | 54 / 398 |
| Editor changes, Unicode and receipt transfers | 32.28 / 47.91 | 34 / 168 |
| Shipment corrections, orders and spreadsheet exports | 114.31 / 182.93 | 123 / 543 |

OwnDesk finished first in every pair. Across all nine tasks it delivered 59.38 correct jobs per client hour against 30.33 for T3 OS, a 1.96× ratio. The first six tasks alone gave 2.37×. The times include model inference and network delays and exclude desktop cleanup. Both arms achieved the same accuracy.

## Installation size

The [installation breakdown](https://github.com/imraghavojha/owndesk/tree/9eecdc824a73b35ca5d4648f8483731d97a86dab/footprint) includes a clean Openbox-only installation. The private OwnDesk release was larger than the T3 OS desktop files. Counting shared packages, fonts and media tools changes the gap.

## Two ways to avoid paying startup costs repeatedly

**Reuse the same desktop and browser for related tasks.** On [an earlier XPS run](https://github.com/imraghavojha/owndesk/blob/056cba09c071fac1c6bffd28b8dd4282cb04ab10/bench/cloud-paired/evidence/xps-1a821ae/orders.jsonl), median keyboard order time fell from 7.84 seconds on the first order to 0.60 seconds on subsequent orders. With Playwright the corresponding medians were 8.36 and 0.61 seconds. All 20 orders and downloads passed. This includes the benefit of warm caches.

**For a disposable task, try a temporary profile.** Use `browser(temporary=True)` or `launch("chrome-temp", url, wait=0)`. Keep the regular profile for saved sessions. Temporary profiles were faster in [five of six XPS pairs](https://github.com/imraghavojha/owndesk/blob/056cba09c071fac1c6bffd28b8dd4282cb04ab10/bench/cloud-paired/evidence/xps-1a821ae/storage.jsonl). Both modes preserve downloaded files on stop. See [runtime storage limits](operations.md#temporary-browser-profiles).

## Earlier comparisons

The frozen [T3 OS 0.0.6 baseline](https://github.com/imraghavojha/owndesk/blob/056cba09c071fac1c6bffd28b8dd4282cb04ab10/docs/t3os-speed.md) and [desktop manager rollout](https://github.com/imraghavojha/owndesk/blob/056cba09c071fac1c6bffd28b8dd4282cb04ab10/docs/desktop-manager.md) include the original XPS deployment, all ten campaigns, failed attempts, the historical checkers and their inputs.

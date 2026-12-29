# OwnDesk and T3 OS desktop performance

Use [the comparison lab](../bench/cloud-paired/README.md) for the protocol and [the results archive](https://github.com/imraghavojha/owndesk/tree/evidence/t3os-v0.0.8) for the raw attempts and scores. We compared Openbox on OwnDesk with the desktop tools from [T3 OS 0.0.8](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78). The measurements cover desktop tasks. They do not time the T3 Code application or a full OS installation.

## What the manager reuses

Each Openbox desktop gets its own X server, cookie, private bus, scratch directory, systemd service and lease. The [manager](../lib/pool.py) reuses one connection to systemd. It queries live unit state for each request and forks helpers into the verified service. The [worker factory](../mcp/preload.py) imports dependencies once, then forks a fresh Python process for each MCP client. The [worker](../mcp/worker.py) checks ownership, display, lease, active jobs and human takeover before using the desktop.

The manager and worker factory start on demand and exit when idle. Threads in the same Linux account share its privileges. See [operations and recovery](operations.md#openbox-manager).

## What the measurements show

[Run 52477084578](https://github.com/imraghavojha/owndesk/tree/9eecdc824a73b35ca5d4648f8483731d97a86dab/52477084578) tested [f3bfa69](https://github.com/imraghavojha/owndesk/commit/f3bfa695a9f2cdaeeb4fb55a71bc8227ce0258a1) on four Ubuntu 26.04 runners. The stress test sent web input once a visible page reported focus, which can happen before Chrome paints the page. In the six-task mix, OwnDesk passed 167 of 168 jobs. T3 OS passed 121. OwnDesk submitted one correct order but missed the CSV download with four desktops active.

| Measurement | OwnDesk relative to T3 OS |
|---|---:|
| Time to finish the 120 jobs both passed | 0.885 |
| Time through cleanup on batches both passed | 1.018 |
| CPU on those batches | 1.071 |
| Proportional memory on matched samples | 0.897 |

Lower is better. These ratios use medians within and across hosts. Faster editor work did not offset browser startup and shutdown costs on every task. Across **all** attempts, including time spent on failures, the two systems delivered 4,316 and 1,537 correct jobs per hour respectively. The success-rate difference drives much of this throughput gap. OwnDesk ran at 1280×800 and T3 OS at 1440×900.

The [agent trials](https://github.com/imraghavojha/owndesk/tree/9eecdc824a73b35ca5d4648f8483731d97a86dab/model) tested a different question. How long did the same model take to complete each task using the tools it chose? On one guest, GPT-6.3 Astra at high effort passed all nine web tasks on both desktops. Median elapsed times were 45.5 seconds on OwnDesk and 130.7 seconds on T3 OS. They include inference and network delays and exclude desktop cleanup. The OwnDesk agent used Playwright. The T3 OS agent used desktop controls.

The [installation breakdown](https://github.com/imraghavojha/owndesk/tree/9eecdc824a73b35ca5d4648f8483731d97a86dab/footprint) includes a clean Openbox-only installation. The private OwnDesk release was larger than the T3 OS desktop files. Counting shared packages, fonts and media tools changes the gap.

## Two ways to avoid paying startup costs repeatedly

**Reuse the same desktop and browser for related tasks.** On [an earlier XPS run](https://github.com/imraghavojha/owndesk/blob/056cba09c071fac1c6bffd28b8dd4282cb04ab10/bench/cloud-paired/evidence/xps-1a821ae/orders.jsonl), median keyboard order time fell from 7.84 seconds on the first order to 0.60 seconds on subsequent orders. With Playwright the corresponding medians were 8.36 and 0.61 seconds. All 20 orders and downloads passed. This includes the benefit of warm caches.

**For a disposable task, try a temporary profile.** Use `browser(temporary=True)` or `launch("chrome-temp", url, wait=0)`. Keep the regular profile for saved sessions. Temporary profiles were faster in [five of six XPS pairs](https://github.com/imraghavojha/owndesk/blob/056cba09c071fac1c6bffd28b8dd4282cb04ab10/bench/cloud-paired/evidence/xps-1a821ae/storage.jsonl). Both modes preserve downloaded files on stop. See [runtime storage limits](operations.md#temporary-browser-profiles).

## Earlier comparisons

The frozen [T3 OS 0.0.6 baseline](https://github.com/imraghavojha/owndesk/blob/056cba09c071fac1c6bffd28b8dd4282cb04ab10/docs/t3os-speed.md) and [desktop manager rollout](https://github.com/imraghavojha/owndesk/blob/056cba09c071fac1c6bffd28b8dd4282cb04ab10/docs/desktop-manager.md) include the original XPS deployment, all ten campaigns, failed attempts, the historical checkers and their inputs.

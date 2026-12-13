# Release measurements

[Return to review](round2.md) · [Reproduce](verification.md#release-candidate) · [Attempts](evidence/round2/attempts.csv) · [Run IDs and record digests](evidence/round2/runs.csv)

Each arrow reads control A → frozen candidate B. Use the paired columns within one section. The two sets ran on different VMs. A dash indicates an unavailable or inapplicable measurement. Each VM alternated the installations and kept the workload and limits fixed. A row reports pooled medians unless labeled otherwise. SD is the sample standard deviation. A p95 from fewer than 20 observations is the maximum. Desktops and repeated inputs on the same VM are correlated. Values are rounded after aggregation. Independent medians need not sum to the median of the whole.

Whole memory includes shared user services and browser children. Direct OwnDesk includes the front, worker, launcher, session and clipboard helpers. The display, apps and Playwright are additional costs. See the [complete accounting definitions](verification.md#reproduce-the-resource-comparison).

[Original main](#original-main) · [Previous optimized release](#previous-optimized-release) · [Failed workflows](#failed-and-incomplete-workflows) · [Runner inventory](#runner-inventory)

## Original main

A is `7235f46117b46d11222d0162d95fe602c10c90d2`. B is `e99abd9f8c0c345c74220965e6445e0fdee9ea88`.

The recorded outcomes include failures and partial VMs. Rows are pool samples in compare, trace sessions for the web plans, complete diagnostic arms in profile and individual attempted inputs in first. The matched column counts complete series used for timing, including complete first-input series with missed actions. Missing counts planned rows absent from the log. A rejected measurement or teardown failure can fail CI even with no negative grade in the recorded rows.

| Suite | VMs | CI passed | Matched | A successful / recorded | B successful / recorded | Missing |
|---|---:|---:|---:|---:|---:|---:|
| compare | 6 | 6 | 6 | 288/288 | 288/288 | 0 |
| profile | 2 | 1 | 1 | 1/1 | 2/2 | 1 |
| web | 6 | 6 | 6 | 72/72 | 72/72 | 0 |
| pressure | 4 | 0 | 0 | 0/4 | 2/2 | 10 |
| reclaim | 4 | 0 | 0 | 1/5 | 3/3 | 8 |
| budget | 4 | 0 | 0 | 0/4 | 2/2 | 10 |
| endurance | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| first | 4 | 4 | 4 | 224/224 | 224/224 | 0 |
| first-pressure | 4 | 2 | 2 | 176/179 | 224/224 | 45 |

### Settled PSS in MiB

Each row gives the whole pool, the sample SD of that total, the typical single desktop excluding shared services, direct OwnDesk processes across the pool, and components. The last column counts VMs where the candidate's median whole PSS was lower, equal or higher. Each VM contributes two samples per arm per row. The CLI-only workload has no MCP processes.

| Work, count and profile | Pools per arm | Whole | SD | One desktop | OwnDesk | Fronts | Workers | Shared | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 151.2 → 84.9 | 1.0 → 0.5 | 145.6 → 79.4 | 9.3 → 2.9 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 1 returning | 12 | 148.0 → 85.0 | 0.6 → 0.4 | 142.4 → 79.4 | 9.3 → 2.9 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 2 fresh | 12 | 231.1 → 138.0 | 0.6 → 0.4 | 112.8 → 66.2 | 18.2 → 5.5 | 0 → 0 | 0 → 0 | 5.5 → 5.5 | 6/0/0 |
| bare 2 returning | 12 | 225.4 → 137.7 | 0.6 → 0.3 | 109.9 → 66.1 | 18.2 → 5.5 | 0 → 0 | 0 → 0 | 5.5 → 5.5 | 6/0/0 |
| bare 4 fresh | 12 | 388.2 → 241.4 | 0.4 → 0.5 | 95.6 → 58.9 | 35.1 → 10.5 | 0 → 0 | 0 → 0 | 5.5 → 5.4 | 6/0/0 |
| bare 4 returning | 12 | 377.0 → 241.3 | 0.3 → 0.4 | 92.8 → 58.9 | 35.1 → 10.5 | 0 → 0 | 0 → 0 | 5.5 → 5.4 | 6/0/0 |
| idle 1 fresh | 12 | 211.5 → 97.8 | 0.6 → 0.5 | 205.9 → 92.2 | 70.3 → 15.7 | 41.03 → 0.96 | 20.2 → 11.9 | 5.6 → 5.5 | 6/0/0 |
| idle 1 returning | 12 | 208.9 → 97.6 | 0.5 → 0.5 | 203.3 → 92.1 | 70.2 → 15.7 | 41.03 → 0.96 | 20.2 → 11.9 | 5.6 → 5.5 | 6/0/0 |
| idle 2 fresh | 12 | 346.4 → 162.5 | 0.5 → 0.4 | 170.5 → 78.5 | 133.7 → 30.2 | 79.79 → 1.27 | 36.4 → 23.4 | 5.5 → 5.5 | 6/0/0 |
| idle 2 returning | 12 | 340.7 → 162.4 | 0.4 → 0.5 | 167.6 → 78.4 | 133.7 → 30.2 | 79.79 → 1.27 | 36.3 → 23.4 | 5.5 → 5.5 | 6/0/0 |
| idle 4 fresh | 12 | 610.5 → 288.8 | 0.5 → 0.2 | 151.2 → 70.8 | 257.8 → 58.2 | 155.78 → 1.87 | 68.0 → 45.9 | 5.5 → 5.4 | 6/0/0 |
| idle 4 returning | 12 | 599.5 → 288.8 | 0.4 → 0.4 | 148.5 → 70.8 | 257.8 → 58.2 | 155.80 → 1.87 | 68.0 → 45.9 | 5.5 → 5.4 | 6/0/0 |
| native 1 fresh | 12 | 232.5 → 130.1 | 0.6 → 0.4 | 226.9 → 124.5 | 74.2 → 30.5 | 40.98 → 0.95 | 24.2 → 20.7 | 5.6 → 5.6 | 6/0/0 |
| native 1 returning | 12 | 229.7 → 130.1 | 0.7 → 0.4 | 224.2 → 124.4 | 74.2 → 30.5 | 40.99 → 0.96 | 24.2 → 20.7 | 5.6 → 5.6 | 6/0/0 |
| native 2 fresh | 12 | 385.1 → 220.5 | 0.4 → 0.5 | 189.8 → 107.5 | 141.4 → 55.8 | 79.70 → 1.27 | 44.3 → 37.6 | 5.5 → 5.5 | 6/0/0 |
| native 2 returning | 12 | 379.6 → 220.3 | 0.3 → 0.3 | 187.0 → 107.4 | 141.4 → 55.8 | 79.70 → 1.27 | 44.3 → 37.5 | 5.5 → 5.6 | 6/0/0 |
| native 4 fresh | 12 | 684.5 → 396.5 | 0.5 → 0.4 | 169.7 → 97.7 | 273.2 → 105.0 | 155.64 → 1.86 | 83.8 → 70.1 | 5.5 → 5.5 | 6/0/0 |
| native 4 returning | 12 | 673.1 → 396.5 | 0.3 → 0.3 | 166.9 → 97.7 | 273.2 → 105.0 | 155.65 → 1.87 | 83.8 → 70.1 | 5.5 → 5.5 | 6/0/0 |
| chrome 1 fresh | 12 | 752.0 → 637.0 | 6.4 → 6.9 | 746.3 → 631.3 | 85.7 → 42.3 | 40.91 → 0.94 | 35.7 → 32.5 | 5.5 → 5.5 | 6/0/0 |
| chrome 1 returning | 12 | 720.5 → 606.8 | 7.7 → 8.5 | 714.9 → 601.3 | 85.8 → 42.3 | 40.93 → 0.94 | 35.8 → 32.5 | 5.5 → 5.6 | 6/0/0 |
| chrome 2 fresh | 12 | 1,151.2 → 974.5 | 7.5 → 7.8 | 577.4 → 483.9 | 163.9 → 78.9 | 79.55 → 1.24 | 66.8 → 60.5 | 5.5 → 5.5 | 6/0/0 |
| chrome 2 returning | 12 | 1,101.4 → 917.0 | 6.6 → 12.6 | 548.1 → 456.4 | 163.9 → 78.9 | 79.56 → 1.24 | 66.9 → 60.4 | 5.5 → 5.5 | 6/0/0 |
| chrome 4 fresh | 12 | 1,933.1 → 1,605.6 | 8.6 → 10.9 | 479.3 → 398.6 | 317.4 → 150.5 | 155.35 → 1.82 | 128.2 → 115.3 | 5.5 → 5.5 | 6/0/0 |
| chrome 4 returning | 12 | 1,839.5 → 1,519.7 | 11.5 → 12.9 | 459.7 → 378.7 | 317.6 → 150.4 | 155.36 → 1.82 | 128.3 → 115.3 | 5.5 → 5.5 | 6/0/0 |

### Response and shutdown in milliseconds

Each time cell gives p50/p95. A cold result is a decoded frame for bare CLI, an empty window list at idle, or a verified screen change for a native or Chrome edit. Desktops in a pool start sequentially. Warm actions run concurrently, six per connected desktop. Explicit stop excludes disconnect, which is a separate pool time. The last column counts VMs by median cold latency.

| Work, count and profile | Starts per arm | Cold | Cold SD | Warm | Pool disconnect | Stop | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 3,262/7,174 → 754/3,417 | 1,437 → 981 | — | — | 241/258 → 139/153 | 6/0/0 |
| bare 1 returning | 12 | 2,807/3,120 → 582/819 | 133 → 95 | — | — | 242/257 → 139/152 | 6/0/0 |
| bare 2 fresh | 24 | 3,223/3,541 → 625/874 | 119 → 117 | — | — | 242/259 → 139/153 | 6/0/0 |
| bare 2 returning | 24 | 2,808/3,131 → 583/816 | 138 → 94 | — | — | 241/256 → 139/152 | 6/0/0 |
| bare 4 fresh | 48 | 3,225/3,765 → 628/875 | 186 → 114 | — | — | 243/261 → 140/155 | 6/0/0 |
| bare 4 returning | 48 | 2,805/3,131 → 582/819 | 128 → 94 | — | — | 243/260 → 139/154 | 6/0/0 |
| idle 1 fresh | 12 | 3,559/3,996 → 598/878 | 169 → 117 | 28/40 → 13/19 | 65.6/85.7 → 2.2/3.2 | 240/258 → 137/152 | 6/0/0 |
| idle 1 returning | 12 | 3,128/3,580 → 591/827 | 185 → 94 | 28/41 → 13/19 | 65.4/90.1 → 2.0/3.1 | 242/259 → 139/153 | 6/0/0 |
| idle 2 fresh | 24 | 3,557/3,989 → 591/865 | 166 → 112 | 34/54 → 19/29 | 133.4/175.2 → 4.0/6.4 | 242/257 → 137/153 | 6/0/0 |
| idle 2 returning | 24 | 3,140/3,595 → 591/809 | 190 → 89 | 34/56 → 19/30 | 133.8/190.3 → 4.1/6.6 | 241/257 → 139/154 | 6/0/0 |
| idle 4 fresh | 48 | 3,552/4,049 → 599/870 | 186 → 110 | 58/97 → 29/50 | 258.8/430.9 → 8.0/12.7 | 243/260 → 138/156 | 6/0/0 |
| idle 4 returning | 48 | 3,138/3,630 → 592/818 | 176 → 92 | 56/96 → 29/52 | 263.8/431.8 → 7.7/12.3 | 242/260 → 138/155 | 6/0/0 |
| native 1 fresh | 12 | 4,204/4,693 → 1,081/1,472 | 194 → 152 | 133/144 → 116/120 | 66.0/88.7 → 2.7/4.1 | 241/260 → 139/202 | 6/0/0 |
| native 1 returning | 12 | 3,782/4,280 → 1,081/1,359 | 195 → 114 | 133/144 → 116/120 | 66.7/83.9 → 2.5/4.2 | 243/260 → 139/205 | 6/0/0 |
| native 2 fresh | 24 | 4,200/4,951 → 1,083/1,419 | 244 → 138 | 140/160 → 121/132 | 132.6/205.4 → 6.3/11.6 | 242/258 → 141/213 | 6/0/0 |
| native 2 returning | 24 | 3,789/4,341 → 1,078/1,371 | 213 → 115 | 141/161 → 121/132 | 133.1/199.9 → 6.1/9.4 | 242/260 → 139/211 | 6/0/0 |
| native 4 fresh | 48 | 4,208/4,776 → 1,116/1,438 | 218 → 137 | 161/201 → 133/152 | 261.8/425.5 → 9.7/15.0 | 242/261 → 139/207 | 6/0/0 |
| native 4 returning | 48 | 3,787/4,309 → 1,079/1,383 | 203 → 123 | 161/200 → 133/153 | 269.5/348.9 → 9.2/15.1 | 242/259 → 139/206 | 6/0/0 |
| chrome 1 fresh | 12 | 5,752/13,744 → 1,789/7,586 | 3,029 → 2,055 | 133/145 → 116/120 | 68.6/107.6 → 5.0/6.8 | 448/659 → 242/375 | 6/0/0 |
| chrome 1 returning | 12 | 5,168/5,985 → 1,483/2,057 | 342 → 248 | 133/144 → 116/121 | 68.9/90.1 → 5.1/7.8 | 347/466 → 240/317 | 6/0/0 |
| chrome 2 fresh | 24 | 5,604/6,470 → 1,610/2,680 | 320 → 386 | 142/162 → 122/134 | 140.2/206.2 → 11.7/15.4 | 444/467 → 243/316 | 6/0/0 |
| chrome 2 returning | 24 | 5,155/5,981 → 1,469/2,102 | 342 → 259 | 141/161 → 122/133 | 138.0/224.7 → 10.2/22.1 | 246/471 → 242/320 | 6/0/0 |
| chrome 4 fresh | 48 | 5,594/6,423 → 1,992/2,786 | 331 → 426 | 165/211 → 135/158 | 283.7/364.6 → 26.8/39.8 | 446/675 → 241/320 | 6/0/0 |
| chrome 4 returning | 48 | 5,163/5,945 → 1,466/2,124 | 319 → 259 | 165/204 → 134/155 | 275.7/373.6 → 23.6/36.2 | 446/674 → 241/316 | 6/0/0 |

### Text and first screenshot

Each desktop makes one explicit view(0) call after its warm actions. It is the first screenshot for the connected worker. Native and Chrome traces first query the window list and the accessibility tree. Timings are p50/p95 in ms. The last three columns show the median component and whole-pool PSS after the trace in MiB. The idle worker can defer loading image libraries until this call.

| Work, count and profile | Calls each per arm | Windows | Tree | View | Fronts | Workers | Whole |
|---|---:|---:|---:|---:|---:|---:|---:|
| idle 1 fresh | 12 | — | — | 58.7/91.8 → 50.0/66.4 | 41.07 → 1.02 | 31.1 → 19.9 | 222.4 → 106.0 |
| idle 1 returning | 12 | — | — | 56.5/88.4 → 46.4/63.0 | 41.06 → 1.02 | 31.0 → 19.8 | 219.8 → 105.8 |
| idle 2 fresh | 24 | — | — | 58.5/87.3 → 46.8/64.9 | 79.88 → 1.39 | 57.9 → 38.5 | 368.1 → 178.0 |
| idle 2 returning | 24 | — | — | 58.2/89.9 → 47.4/66.1 | 79.88 → 1.39 | 57.8 → 38.4 | 362.3 → 177.8 |
| idle 4 fresh | 48 | — | — | 58.2/90.5 → 47.4/65.4 | 156.01 → 2.12 | 110.7 → 74.9 | 653.5 → 318.6 |
| idle 4 returning | 48 | — | — | 58.3/90.3 → 47.2/66.5 | 156.01 → 2.12 | 110.8 → 74.9 | 642.5 → 318.5 |
| native 1 fresh | 12 | 28.0/39.3 → 14.8/19.6 | 75.6/110.5 → 45.8/64.8 | 54.0/85.0 → 37.9/51.1 | 41.06 → 1.04 | 30.9 → 26.1 | 239.5 → 135.6 |
| native 1 returning | 12 | 28.6/40.6 → 14.8/19.6 | 75.6/109.6 → 46.2/65.3 | 54.8/84.5 → 37.2/50.7 | 41.07 → 1.04 | 30.9 → 26.1 | 236.6 → 135.6 |
| native 2 fresh | 24 | 29.2/41.7 → 14.3/20.5 | 77.7/114.1 → 45.5/63.7 | 56.6/87.2 → 38.4/52.7 | 79.88 → 1.45 | 57.6 → 48.1 | 399.0 → 231.3 |
| native 2 returning | 24 | 28.7/42.9 → 14.4/20.4 | 77.5/117.1 → 45.4/65.3 | 56.7/88.4 → 37.9/53.1 | 79.90 → 1.45 | 57.7 → 48.0 | 393.2 → 231.1 |
| native 4 fresh | 48 | 28.2/42.8 → 14.1/20.6 | 76.0/116.8 → 45.5/67.7 | 55.4/87.2 → 37.9/52.9 | 156.05 → 2.22 | 110.3 → 90.9 | 711.7 → 417.7 |
| native 4 returning | 48 | 28.5/40.9 → 13.7/20.7 | 76.1/112.2 → 44.9/66.3 | 56.0/85.2 → 37.2/52.5 | 156.06 → 2.22 | 110.3 → 90.9 | 700.3 → 417.6 |
| chrome 1 fresh | 12 | 29.2/43.7 → 14.3/20.9 | 104.2/150.8 → 75.8/111.0 | 56.4/86.7 → 39.5/53.4 | 41.15 → 1.07 | 42.4 → 37.9 | 760.3 → 643.1 |
| chrome 1 returning | 12 | 29.0/43.1 → 14.3/21.0 | 102.4/150.5 → 75.8/114.6 | 56.4/85.7 → 38.9/52.8 | 41.16 → 1.07 | 42.5 → 37.8 | 728.7 → 613.2 |
| chrome 2 fresh | 24 | 29.5/45.0 → 14.5/21.7 | 102.5/156.8 → 76.5/113.5 | 58.2/90.0 → 40.6/54.7 | 80.02 → 1.49 | 80.4 → 71.1 | 1,167.2 → 975.2 |
| chrome 2 returning | 24 | 29.1/45.8 → 14.3/21.5 | 103.2/158.4 → 76.5/113.4 | 58.4/89.8 → 40.8/55.0 | 80.04 → 1.49 | 81.1 → 71.1 | 1,117.8 → 928.5 |
| chrome 4 fresh | 48 | 29.4/43.8 → 14.1/23.2 | 102.9/154.5 → 75.5/115.5 | 58.0/87.9 → 39.8/55.6 | 156.36 → 2.32 | 155.6 → 136.3 | 1,963.0 → 1,617.8 |
| chrome 4 returning | 48 | 29.6/44.3 → 14.2/21.8 | 103.6/155.8 → 76.3/114.5 | 58.2/87.0 → 39.4/54.7 | 156.37 → 2.32 | 156.4 → 136.2 | 1,871.8 → 1,542.5 |

### Installed browser and display costs

One simple Chrome page per desktop in the base comparison. Process counts, component PSS in MiB and host counters are pool medians. The host columns measure the whole VM and can include other activity. The host swap change is independent of process SwapPss.

| Work, count and profile | Chrome | Playwright | Display | Processes | Chrome processes | Host PSI some µs | Available MiB | Swap Δ MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| chrome 1 fresh | 403.3 → 404.1 | 122.6 → 109.2 | 121.3 → 68.5 | 39.0 → 38.0 | 16.0 → 16.0 | 0 → 0 | 14,224 → 14,292 | 0 → 0 |
| chrome 1 returning | 373.7 → 374.5 | 122.8 → 109.2 | 118.6 → 68.7 | 35.0 → 34.0 | 12.0 → 12.0 | 0 → 0 | 14,262 → 14,331 | 0 → 0 |
| chrome 2 fresh | 577.2 → 592.3 | 196.0 → 169.2 | 185.8 → 117.0 | 75.0 → 74.0 | 31.0 → 32.0 | 0 → 0 | 13,788 → 13,932 | 0 → 0 |
| chrome 2 returning | 533.1 → 534.8 | 196.1 → 168.8 | 180.1 → 117.2 | 68.0 → 66.0 | 24.0 → 24.0 | 0 → 0 | 13,865 → 14,025 | 0 → 0 |
| chrome 4 fresh | 912.1 → 928.9 | 343.6 → 287.4 | 313.3 → 212.5 | 147.0 → 144.0 | 61.0 → 62.0 | 0 → 0 | 12,952 → 13,225 | 0 → 0 |
| chrome 4 returning | 831.1 → 842.3 | 343.0 → 287.8 | 302.3 → 212.3 | 134.0 → 130.0 | 48.0 → 48.0 | 0 → 0 | 13,076 → 13,362 | 0 → 0 |

### First Chrome use on each comparison VM

The base comparison opens one fresh Chrome desktop after the nonbrowser cases. Each VM has four such fresh starts, one per arm cycle. Only the first uses Chrome before the other arm has launched it. The table keeps its measured latency, user-slice I/O pressure time and major page faults. The last two columns show medians for the remaining fresh starts of each arm on that VM. They illustrate the order effect and have unequal counts. Every first use remains in the comparison above. I/O stalls can overlap other work and cannot be subtracted as a correction.

| VM run | First | Cold ms | Activation ms | I/O some ms | Major faults | Later A ms | Later B ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 49055150421 | A | 13,744 | 2,908 | 6,909 | 2,881 | 5,484 | 1,511 |
| 49055152396 | B | 6,318 | 477 | 3,229 | 2,896 | 5,587 | 1,567 |
| 49055154635 | A | 12,814 | 3,024 | 6,677 | 2,887 | 5,530 | 1,513 |
| 49055338869 | B | 2,907 | 663 | 674 | 2,871 | 6,355 | 2,238 |
| 49055341524 | A | 9,974 | 3,045 | 3,887 | 2,892 | 5,882 | 2,012 |
| 49055344053 | B | 7,586 | 466 | 4,461 | 2,891 | 5,597 | 1,535 |

### CPU seconds, peaks and disk

Each value is the pool median. Idle covers eight seconds after a six-second settle. Trace includes the six warm calls, text checks and a screenshot. Whole lifecycle includes start, verification, idle, queue or handoff when applicable, and cleanup. The user slice includes the manager, shared services, browser children and short-lived helpers. Direct CPU is an attribution estimate from observed process and waited-child counters. See the [accounting rules](verification.md#reproduce-the-resource-comparison). Peak is growth of the user-slice high-water mark in MiB. Disk is the net allocation change after stop in MiB.

| Work, count and profile | Start | Idle | Direct idle | Trace | Direct trace | Lifecycle | Peak growth | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 1.45 → 0.78 | 0.005 → 0.003 | 0.001 → 0 | — | — | 1.71 → 0.95 | 93.6 → 70.7 | 0.1 → 0.1 |
| bare 1 returning | 0.91 → 0.66 | 0.005 → 0.004 | 0.001 → 0 | — | — | 1.15 → 0.84 | 93.1 → 69.4 | 0.0 → 0.0 |
| bare 2 fresh | 2.63 → 1.41 | 0.007 → 0.004 | 0.002 → 0 | — | — | 3.10 → 1.74 | 176.3 → 125.4 | 0.3 → 0.3 |
| bare 2 returning | 1.85 → 1.34 | 0.007 → 0.004 | 0.002 → 0 | — | — | 2.31 → 1.67 | 170.2 → 124.4 | 0.0 → 0.0 |
| bare 4 fresh | 5.34 → 2.89 | 0.010 → 0.006 | 0.004 → 0 | — | — | 6.28 → 3.61 | 346.5 → 236.1 | 0.6 → 0.6 |
| bare 4 returning | 3.69 → 2.66 | 0.011 → 0.005 | 0.004 → 0 | — | — | 4.62 → 3.30 | 330.0 → 234.7 | 0.0 → 0.0 |
| idle 1 fresh | 1.67 → 0.71 | 0.005 → 0.003 | 0.001 → 0 | 0.218 → 0.123 | 0.189 → 0.108 | 2.18 → 1.01 | 147.6 → 77.1 | 0.1 → 0.1 |
| idle 1 returning | 1.23 → 0.68 | 0.005 → 0.003 | 0.001 → 0 | 0.221 → 0.123 | 0.191 → 0.108 | 1.75 → 0.98 | 144.1 → 76.3 | 0 → 0 |
| idle 2 fresh | 3.33 → 1.42 | 0.007 → 0.004 | 0.002 → 0 | 0.430 → 0.242 | 0.363 → 0.216 | 4.38 → 2.00 | 297.1 → 150.9 | 0.3 → 0.2 |
| idle 2 returning | 2.53 → 1.34 | 0.007 → 0.004 | 0.002 → 0 | 0.428 → 0.242 | 0.365 → 0.207 | 3.56 → 1.91 | 295.7 → 155.4 | 0 → 0 |
| idle 4 fresh | 6.69 → 2.88 | 0.009 → 0.006 | 0.003 → 0 | 0.862 → 0.482 | 0.717 → 0.423 | 8.75 → 4.02 | 590.7 → 298.5 | 0.5 → 0.5 |
| idle 4 returning | 5.02 → 2.71 | 0.011 → 0.005 | 0.004 → 0 | 0.859 → 0.484 | 0.727 → 0.421 | 7.09 → 3.84 | 583.7 → 298.0 | 0 → 0 |
| native 1 fresh | 1.91 → 0.97 | 0.011 → 0.009 | 0.001 → 0 | 0.387 → 0.208 | 0.309 → 0.163 | 3.06 → 1.79 | 190.4 → 126.5 | 0.1 → 0.1 |
| native 1 returning | 1.50 → 0.93 | 0.011 → 0.010 | 0.001 → 0 | 0.390 → 0.206 | 0.310 → 0.158 | 2.69 → 1.75 | 187.3 → 126.1 | 0.0 → 0.0 |
| native 2 fresh | 3.88 → 1.98 | 0.015 → 0.015 | 0.002 → 0 | 0.780 → 0.401 | 0.604 → 0.309 | 6.98 → 3.79 | 330.0 → 202.9 | 0.3 → 0.2 |
| native 2 returning | 3.16 → 1.89 | 0.016 → 0.015 | 0.002 → 0 | 0.761 → 0.398 | 0.607 → 0.308 | 6.27 → 3.69 | 323.9 → 202.2 | 0 → 0 |
| native 4 fresh | 7.77 → 3.89 | 0.018 → 0.021 | 0.005 → 0 | 1.456 → 0.786 | 1.170 → 0.610 | 10.55 → 5.61 | 652.6 → 397.5 | 0.5 → 0.5 |
| native 4 returning | 6.16 → 3.80 | 0.019 → 0.023 | 0.005 → 0 | 1.477 → 0.776 | 1.190 → 0.612 | 8.97 → 5.48 | 640.4 → 400.6 | 0 → 0 |
| chrome 1 fresh | 3.32 → 2.42 | 0.040 → 0.035 | 0.001 → 0 | 0.491 → 0.288 | 0.355 → 0.187 | 5.13 → 3.88 | 448.0 → 372.8 | 7.2 → 7.2 |
| chrome 1 returning | 2.73 → 2.24 | 0.036 → 0.033 | 0.001 → 0 | 0.485 → 0.288 | 0.349 → 0.176 | 3.76 → 2.99 | 410.4 → 337.4 | 0.1 → 0.1 |
| chrome 2 fresh | 7.30 → 4.98 | 0.089 → 0.072 | 0.002 → 0 | 0.946 → 0.576 | 0.672 → 0.353 | 10.04 → 7.66 | 885.8 → 738.2 | 14.4 → 14.4 |
| chrome 2 returning | 5.57 → 4.43 | 0.067 → 0.066 | 0.002 → 0 | 0.951 → 0.565 | 0.675 → 0.361 | 7.56 → 5.86 | 803.8 → 657.9 | 0.2 → 0.2 |
| chrome 4 fresh | 15.10 → 11.56 | 0.206 → 0.153 | 0.004 → 0 | 1.892 → 1.098 | 1.344 → 0.699 | 20.03 → 15.18 | 1,744.2 → 1,456.1 | 28.8 → 28.8 |
| chrome 4 returning | 11.27 → 8.98 | 0.145 → 0.113 | 0.004 → 0 | 1.906 → 1.088 | 1.346 → 0.710 | 15.24 → 11.59 | 1,585.7 → 1,303.2 | 0.4 → 0.4 |

### Queued admission and human takeover

Queue tests add a third request with two occupied slots. Time includes deliberately retiring one client. The other desktop must retain its verified content. Handoff tests on one native desktop measure the listener, the parked session and the first confirmed response after explicit release. The external viewer is tested separately. Time cells give p50/p95 in ms.

| Profile | Trials each per arm | Queue | Free to ready | Handoff | Release | Parked MiB | Parked CPU s / 8 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| fresh | 12 | 8,221/8,736 → 760/1,056 | 7,839/8,266 → 554/735 | 301/374 → 299/382 | 91/112 → 72/85 | 267.0 → 163.3 | 0.011 → 0.009 |
| returning | 12 | 8,215/8,736 → 706/1,051 | 7,836/8,252 → 503/737 | 289/374 → 277/355 | 90/114 → 71/89 | 264.0 → 163.3 | 0.011 → 0.009 |

### Three-tab Chrome with Playwright

The local catalog requires a receipt, CSV, iframe interaction, saved edits and a rendered canvas. Cold time covers a verified initial download and three usable tabs. Each web trace performs four orders per desktop. Pressure traces use two desktops and 16 orders each. Endurance uses two desktops and 97 orders each over at least 32 minutes. Settled and active are whole PSS before and after the trace. Retained follows 30 seconds of quiet. All memory columns are in MiB.

**pressure** has no complete matched VM. See the failed attempts above.

**budget** has no complete matched VM. See the failed attempts above.

**reclaim** has no complete matched VM. See the failed attempts above.

| Case | Pools per arm | Settled | Active | Active SD | Retained | Active + SwapPss | Slice peak | Active lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 12 | 843.2 → 721.8 | 896.5 → 767.6 | 6.8 → 2.5 | 837.9 → 708.8 | 896.5 → 767.6 | 1,755.2 → 1,678.9 | 6/0/0 |
| 1 returning | 12 | 814.0 → 695.5 | 867.2 → 744.9 | 5.7 → 2.8 | 812.4 → 690.3 | 867.2 → 744.9 | 1,741.9 → 1,667.7 | 6/0/0 |
| 2 fresh | 12 | 1,324.1 → 1,133.5 | 1,415.0 → 1,196.5 | 7.2 → 6.1 | 1,303.6 → 1,095.8 | 1,415.0 → 1,196.5 | 2,326.8 → 2,168.7 | 6/0/0 |
| 2 returning | 12 | 1,280.7 → 1,086.0 | 1,377.5 → 1,166.2 | 11.8 → 8.3 | 1,256.4 → 1,059.5 | 1,377.5 → 1,166.2 | 2,276.7 → 2,127.1 | 6/0/0 |
| 4 fresh | 12 | 2,259.3 → 1,923.4 | 2,413.0 → 2,052.8 | 13.5 → 16.1 | 2,246.3 → 1,861.9 | 2,413.0 → 2,052.8 | 3,415.1 → 3,103.5 | 6/0/0 |
| 4 returning | 12 | 2,177.4 → 1,852.0 | 2,350.0 → 2,011.5 | 18.8 → 13.0 | 2,150.3 → 1,790.7 | 2,350.0 → 2,011.5 | 3,330.8 → 3,046.4 | 6/0/0 |
| endurance | 2 | 1,325.4 → 1,138.0 | 1,380.7 → 1,180.5 | 14.8 → 10.3 | 1,350.4 → 1,150.6 | 1,380.7 → 1,180.5 | 2,142.1 → 1,983.1 | 2/0/0 |

Active components and process counts are pool medians. The display column includes TigerVNC and the main XFCE processes. A fractional count is a median of integer counts. Disk is net allocation after shutdown in MiB.

| Case | OwnDesk | Display | Chrome | Node driver | Processes | Chrome processes | Renderers | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 95.5 → 47.3 | 121.4 → 68.5 | 528.8 → 530.2 | 130.9 → 109.6 | 42.0 → 41.0 | 19.0 → 19.0 | 9.0 → 9.0 | 7.3 → 7.3 |
| 1 returning | 95.4 → 47.3 | 118.5 → 68.5 | 503.9 → 506.7 | 130.7 → 109.7 | 38.0 → 37.0 | 15.0 → 15.0 | 5.0 → 5.0 | 0.2 → 0.2 |
| 2 fresh | 183.9 → 89.1 | 185.7 → 116.9 | 805.8 → 804.1 | 211.3 → 169.5 | 80.5 → 78.5 | 36.5 → 36.5 | 17.0 → 17.0 | 14.5 → 14.5 |
| 2 returning | 184.2 → 89.0 | 180.2 → 117.0 | 774.8 → 773.3 | 210.5 → 169.5 | 74.0 → 72.0 | 30.0 → 30.0 | 10.0 → 10.0 | 0.3 → 0.3 |
| 4 fresh | 357.8 → 171.0 | 313.8 → 212.5 | 1,324.6 → 1,354.5 | 370.7 → 288.4 | 158.0 → 154.0 | 72.0 → 72.0 | 32.0 → 32.0 | 29.1 → 29.1 |
| 4 returning | 357.9 → 170.8 | 302.6 → 212.6 | 1,272.7 → 1,311.9 | 369.3 → 288.7 | 146.0 → 142.0 | 60.0 → 60.0 | 20.0 → 20.0 | 0.6 → 0.6 |
| endurance | 189.3 → 89.5 | 185.7 → 117.0 | 788.4 → 786.0 | 189.2 → 171.1 | 82.0 → 80.0 | 38.0 → 38.0 | 16.0 → 16.0 | 60.7 → 60.7 |

Times are p50/p95 in milliseconds and CPU is median seconds. Individual order timings include the requested operations on one desktop. The controller separately checks saved state and the final rendering. Lifetime CPU includes initialization and shutdown. The endurance interval includes the scheduled gaps.

| Case | Cold | Orders per arm | Order | Order SD | Trace CPU | Direct trace CPU | Lifetime CPU | Stop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 6,082/14,797 → 2,679/10,340 | 48 | 381/539 → 367/491 | 105 → 56 | 1.77 → 1.66 | 0.27 → 0.18 | 8.27 → 7.15 | 712/763 → 361/445 |
| 1 returning | 5,638/6,556 → 2,167/2,657 | 48 | 364/485 → 365/438 | 55 → 46 | 1.73 → 1.64 | 0.26 → 0.18 | 6.91 → 6.11 | 517/751 → 369/576 |
| 2 fresh | 6,096/6,960 → 2,514/3,292 | 96 | 505/649 → 486/626 | 78 → 66 | 3.68 → 3.50 | 0.53 → 0.37 | 16.48 → 14.61 | 711/749 → 371/470 |
| 2 returning | 5,663/6,529 → 2,134/2,690 | 96 | 500/633 → 476/618 | 70 → 66 | 3.63 → 3.43 | 0.53 → 0.36 | 13.85 → 12.36 | 524/735 → 365/462 |
| 4 fresh | 6,043/6,956 → 2,661/3,348 | 192 | 879/1,166 → 847/1,120 | 141 → 138 | 7.92 → 7.32 | 1.09 → 0.73 | 33.87 → 29.82 | 712/755 → 366/472 |
| 4 returning | 5,628/6,496 → 2,182/2,701 | 192 | 892/1,147 → 841/1,087 | 151 → 131 | 8.00 → 7.25 | 1.10 → 0.74 | 28.78 → 25.27 | 527/754 → 371/447 |
| endurance | 6,113/10,244 → 2,790/15,547 | 388 | 441/521 → 431/497 | 54 → 47 | 82.24 → 78.78 | 7.80 → 4.47 | 95.00 → 89.50 | 498/719 → 325/367 |

### Simultaneous first input

The event count includes every recorded row, even from a failed or partial VM. Timings are p50/p95 for correct inputs on complete series only. The CPU figure is the median for a simultaneous group. Each group must produce one trusted insertion in the intended foreground tab per desktop, with the prior editor untouched. A failed setup can leave planned rows missing.

| Plan | Desktops and profile | A correct | B correct | Timed A / B | A ms | B ms | Series CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| first | 1 alone fresh | 8/8 | 8/8 | 8 / 8 | 5,921/12,728 | 2,032/17,833 | 3.76 → 3.11 |
| first | 1 alone returning | 8/8 | 8/8 | 8 / 8 | 5,217/5,485 | 1,753/1,996 | 2.99 → 2.77 |
| first | 1 editor fresh | 8/8 | 8/8 | 8 / 8 | 6,126/6,451 | 2,290/2,580 | 4.01 → 3.37 |
| first | 1 editor returning | 8/8 | 8/8 | 8 / 8 | 5,703/6,002 | 2,053/2,328 | 3.34 → 3.09 |
| first | 2 alone fresh | 16/16 | 16/16 | 16 / 16 | 6,279/6,742 | 3,323/3,865 | 7.65 → 6.46 |
| first | 2 alone returning | 16/16 | 16/16 | 16 / 16 | 5,696/6,188 | 2,976/3,443 | 6.20 → 5.81 |
| first | 2 editor fresh | 16/16 | 16/16 | 16 / 16 | 6,840/7,362 | 3,629/4,240 | 8.33 → 7.00 |
| first | 2 editor returning | 16/16 | 16/16 | 16 / 16 | 6,202/6,847 | 3,298/3,771 | 6.94 → 6.35 |
| first | 4 alone fresh | 32/32 | 32/32 | 32 / 32 | 9,466/11,100 | 6,720/8,150 | 16.52 → 14.01 |
| first | 4 alone returning | 32/32 | 32/32 | 32 / 32 | 8,102/9,336 | 6,159/7,279 | 13.72 → 12.62 |
| first | 4 editor fresh | 32/32 | 32/32 | 32 / 32 | 10,303/11,832 | 7,247/8,778 | 17.95 → 14.88 |
| first | 4 editor returning | 32/32 | 32/32 | 32 / 32 | 8,839/10,218 | 6,624/8,086 | 15.08 → 13.62 |
| first-pressure | 1 alone fresh | 8/8 | 8/8 | 4 / 4 | 6,414/6,849 | 6,076/11,101 | 4.30 → 3.59 |
| first-pressure | 1 alone returning | 7/7 | 8/8 | 4 / 4 | 6,237/6,345 | 3,650/3,836 | 3.58 → 3.29 |
| first-pressure | 1 editor fresh | 6/6 | 8/8 | 4 / 4 | 6,888/7,155 | 3,720/4,020 | 4.65 → 3.87 |
| first-pressure | 1 editor returning | 6/6 | 8/8 | 4 / 4 | 6,654/6,826 | 3,514/3,712 | 3.90 → 3.45 |
| first-pressure | 2 alone fresh | 13/14 | 16/16 | 8 / 8 | 7,346/7,810 | 3,559/4,803 | 8.09 → 6.95 |
| first-pressure | 2 alone returning | 14/14 | 16/16 | 8 / 8 | 7,364/7,401 | 4,156/4,463 | 6.86 → 6.28 |
| first-pressure | 2 editor fresh | 12/12 | 16/16 | 8 / 8 | 7,855/8,372 | 4,463/5,421 | 8.71 → 7.59 |
| first-pressure | 2 editor returning | 12/12 | 16/16 | 8 / 8 | 7,906/7,969 | 4,286/4,749 | 7.30 → 6.62 |
| first-pressure | 4 alone fresh | 28/28 | 32/32 | 16 / 16 | 11,259/15,222 | 7,710/9,558 | 20.29 → 15.13 |
| first-pressure | 4 alone returning | 23/24 | 32/32 | 16 / 16 | 9,688/11,113 | 6,919/8,228 | 14.72 → 13.22 |
| first-pressure | 4 editor fresh | 24/24 | 32/32 | 16 / 16 | 11,543/15,034 | 8,064/10,531 | 19.85 → 15.39 |
| first-pressure | 4 editor returning | 23/24 | 32/32 | 16 / 16 | 10,128/11,248 | 7,055/8,774 | 15.51 → 13.38 |

### Separate four-desktop diagnostics

Two full minutes after sending the same key to all four displays together. Each arm must return four correct acknowledgments. CPU is in seconds. Final PSS is in MiB. Timer indicates whether the reaper fired during minute two. The diagnostic includes extra instrumentation. No timing samples from this job enter the main comparison.

| Run | Build | Workload | First min | Second min | Total | Direct min 2 | App min 2 | Timer | End PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49055667110 | 7235f46 | native | 0.115 | 0.074 | 0.190 | 0.040 | 0 | 0 | 670.8 |
| 49055667110 | 7235f46 | chrome | 2.591 | 1.672 | 4.262 | 0.037 | 1.458 | 0 | 1,839.1 |
| 49055667110 | e99abd9 | native | 0.084 | 0.035 | 0.118 | 0 | 0 | 0 | 396.9 |
| 49055667110 | e99abd9 | chrome | 0.935 | 2.547 | 3.482 | 0 | 2.217 | 1 | 1,529.6 |

Five low-entropy and five high-entropy screenshots on each default connection. Medians of wall time and retained PSS change relative to the start of each class are shown for each class. The last columns cover total allocated MiB in the separate four-profile disk probe after the first and fourth stops.

| Run | Build | Flat ms | Front Δ MiB | Worker Δ MiB | Detailed ms | Front Δ MiB | Worker Δ MiB | Disk 1 | Disk 4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49055667110 | 7235f46 | 40.63 | 0.00 | 1.27 | 279.70 | 39.82 | 15.27 | 28.76 | 28.36 |
| 49055667110 | e99abd9 | 21.68 | 0.04 | 1.59 | 220.07 | 0.12 | 2.94 | 28.75 | 29.50 |

## Previous optimized release

A is `3850c0fb7bb1e76729d669172952ab87383b0400`. B is `e99abd9f8c0c345c74220965e6445e0fdee9ea88`.

The recorded outcomes include failures and partial VMs. Rows are pool samples in compare, trace sessions for the web plans, complete diagnostic arms in profile and individual attempted inputs in first. The matched column counts complete series used for timing, including complete first-input series with missed actions. Missing counts planned rows absent from the log. A rejected measurement or teardown failure can fail CI even with no negative grade in the recorded rows.

| Suite | VMs | CI passed | Matched | A successful / recorded | B successful / recorded | Missing |
|---|---:|---:|---:|---:|---:|---:|
| compare | 6 | 6 | 6 | 288/288 | 288/288 | 0 |
| profile | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| web | 6 | 6 | 6 | 72/72 | 72/72 | 0 |
| pressure | 4 | 2 | 2 | 4/6 | 6/6 | 4 |
| reclaim | 4 | 3 | 3 | 7/8 | 8/8 | 0 |
| budget | 4 | 4 | 4 | 8/8 | 8/8 | 0 |
| endurance | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| first | 4 | 4 | 4 | 224/224 | 224/224 | 0 |
| first-pressure | 4 | 1 | 4 | 218/224 | 224/224 | 0 |

### Settled PSS in MiB

Each row gives the whole pool, the sample SD of that total, the typical single desktop excluding shared services, direct OwnDesk processes across the pool, and components. The last column counts VMs where the candidate's median whole PSS was lower, equal or higher. Each VM contributes two samples per arm per row. The CLI-only workload has no MCP processes.

| Work, count and profile | Pools per arm | Whole | SD | One desktop | OwnDesk | Fronts | Workers | Shared | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 91.2 → 85.0 | 0.6 → 0.6 | 85.6 → 79.4 | 8.9 → 2.9 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 1 returning | 12 | 91.1 → 84.8 | 0.5 → 0.5 | 85.5 → 79.3 | 8.9 → 2.9 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 2 fresh | 12 | 150.3 → 137.9 | 0.3 → 0.5 | 72.3 → 66.2 | 17.5 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 2 returning | 12 | 150.0 → 137.8 | 0.3 → 0.6 | 72.2 → 66.2 | 17.5 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 4 fresh | 12 | 265.4 → 241.4 | 0.4 → 0.3 | 64.9 → 58.9 | 34.2 → 10.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 4 returning | 12 | 265.2 → 241.1 | 0.3 → 0.5 | 64.9 → 58.9 | 34.2 → 10.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| idle 1 fresh | 12 | 151.8 → 97.7 | 0.5 → 0.5 | 146.2 → 92.2 | 69.7 → 15.4 | 40.81 → 0.96 | 20.1 → 11.6 | 5.6 → 5.5 | 6/0/0 |
| idle 1 returning | 12 | 151.7 → 97.7 | 0.6 → 0.5 | 146.0 → 92.1 | 69.7 → 15.4 | 40.83 → 0.96 | 20.1 → 11.6 | 5.6 → 5.5 | 6/0/0 |
| idle 2 fresh | 12 | 265.3 → 162.4 | 0.5 → 0.4 | 129.9 → 78.4 | 132.9 → 29.8 | 79.60 → 1.27 | 36.3 → 23.0 | 5.6 → 5.5 | 6/0/0 |
| idle 2 returning | 12 | 265.4 → 162.3 | 0.4 → 0.5 | 129.9 → 78.3 | 133.0 → 29.8 | 79.60 → 1.27 | 36.3 → 23.0 | 5.6 → 5.5 | 6/0/0 |
| idle 4 fresh | 12 | 487.6 → 288.7 | 0.5 → 0.5 | 120.5 → 70.8 | 256.8 → 57.7 | 155.69 → 1.87 | 67.8 → 45.4 | 5.6 → 5.5 | 6/0/0 |
| idle 4 returning | 12 | 487.5 → 288.7 | 0.4 → 0.4 | 120.5 → 70.8 | 256.8 → 57.8 | 155.72 → 1.87 | 67.8 → 45.4 | 5.6 → 5.5 | 6/0/0 |
| native 1 fresh | 12 | 169.1 → 130.1 | 0.4 → 0.5 | 163.5 → 124.4 | 69.6 → 30.3 | 40.77 → 0.96 | 20.1 → 20.7 | 5.6 → 5.6 | 6/0/0 |
| native 1 returning | 12 | 169.1 → 130.2 | 0.5 → 0.5 | 163.4 → 124.5 | 69.6 → 30.3 | 40.77 → 0.96 | 20.1 → 20.7 | 5.6 → 5.6 | 6/0/0 |
| native 2 fresh | 12 | 297.3 → 220.2 | 0.4 → 0.4 | 145.9 → 107.2 | 132.7 → 55.6 | 79.50 → 1.27 | 36.2 → 37.5 | 5.6 → 5.6 | 6/0/0 |
| native 2 returning | 12 | 297.3 → 220.3 | 0.3 → 0.4 | 145.8 → 107.3 | 132.8 → 55.6 | 79.51 → 1.27 | 36.3 → 37.5 | 5.6 → 5.6 | 6/0/0 |
| native 4 fresh | 12 | 548.1 → 396.5 | 0.5 → 0.4 | 135.6 → 97.7 | 256.5 → 104.9 | 155.54 → 1.87 | 67.8 → 70.1 | 5.6 → 5.6 | 6/0/0 |
| native 4 returning | 12 | 547.8 → 396.5 | 0.3 → 0.4 | 135.5 → 97.7 | 256.5 → 104.9 | 155.57 → 1.87 | 67.8 → 70.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 1 fresh | 12 | 677.3 → 636.5 | 3.3 → 3.3 | 671.1 → 630.9 | 81.3 → 41.8 | 40.74 → 0.94 | 31.9 → 32.2 | 5.6 → 5.6 | 6/0/0 |
| chrome 1 returning | 12 | 645.8 → 606.0 | 13.8 → 6.7 | 640.2 → 600.3 | 81.4 → 41.8 | 40.74 → 0.94 | 31.9 → 32.2 | 5.6 → 5.6 | 6/0/0 |
| chrome 2 fresh | 12 | 1,037.7 → 971.9 | 4.2 → 2.8 | 519.7 → 483.3 | 155.9 → 78.3 | 79.40 → 1.24 | 59.4 → 60.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 2 returning | 12 | 992.7 → 914.1 | 11.7 → 11.9 | 494.0 → 454.4 | 155.9 → 78.3 | 79.42 → 1.24 | 59.4 → 60.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 4 fresh | 12 | 1,743.5 → 1,606.2 | 3.5 → 8.7 | 433.2 → 395.5 | 302.1 → 149.8 | 155.32 → 1.82 | 113.6 → 114.9 | 5.5 → 5.6 | 6/0/0 |
| chrome 4 returning | 12 | 1,662.2 → 1,515.3 | 24.1 → 28.6 | 415.4 → 377.7 | 302.2 → 149.8 | 155.34 → 1.83 | 113.6 → 114.9 | 5.5 → 5.6 | 6/0/0 |

### Response and shutdown in milliseconds

Each time cell gives p50/p95. A cold result is a decoded frame for bare CLI, an empty window list at idle, or a verified screen change for a native or Chrome edit. Desktops in a pool start sequentially. Warm actions run concurrently, six per connected desktop. Explicit stop excludes disconnect, which is a separate pool time. The last column counts VMs by median cold latency.

| Work, count and profile | Starts per arm | Cold | Cold SD | Warm | Pool disconnect | Stop | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 827/8,103 → 787/1,491 | 2,111 → 294 | — | — | 169/304 → 142/152 | 3/0/3 |
| bare 1 returning | 12 | 663/828 → 652/815 | 110 → 96 | — | — | 168/207 → 142/152 | 6/0/0 |
| bare 2 fresh | 24 | 718/883 → 700/866 | 99 → 108 | — | — | 169/202 → 144/202 | 6/0/0 |
| bare 2 returning | 24 | 668/826 → 655/804 | 103 → 90 | — | — | 169/203 → 143/153 | 6/0/0 |
| bare 4 fresh | 48 | 718/882 → 700/860 | 107 → 108 | — | — | 168/204 → 143/152 | 6/0/0 |
| bare 4 returning | 48 | 689/825 → 650/805 | 109 → 92 | — | — | 170/205 → 142/152 | 6/0/0 |
| idle 1 fresh | 12 | 1,081/1,325 → 716/855 | 149 → 107 | 20/24 → 15/18 | 63.6/76.3 → 2.6/5.2 | 168/203 → 144/152 | 6/0/0 |
| idle 1 returning | 12 | 1,039/1,241 → 659/798 | 142 → 93 | 20/25 → 15/18 | 65.3/76.8 → 2.5/3.4 | 167/203 → 140/151 | 6/0/0 |
| idle 2 fresh | 24 | 1,062/1,298 → 706/860 | 145 → 108 | 24/35 → 19/28 | 129.5/154.8 → 4.4/6.2 | 169/201 → 142/149 | 6/0/0 |
| idle 2 returning | 24 | 1,057/1,246 → 661/798 | 146 → 84 | 24/34 → 19/28 | 129.8/150.5 → 4.3/6.3 | 169/203 → 142/149 | 6/0/0 |
| idle 4 fresh | 48 | 1,060/1,309 → 713/855 | 136 → 107 | 40/64 → 32/50 | 260.6/387.3 → 8.6/11.3 | 168/204 → 141/152 | 6/0/0 |
| idle 4 returning | 48 | 1,043/1,248 → 609/798 | 142 → 84 | 40/61 → 32/52 | 259.4/295.9 → 8.5/11.6 | 168/203 → 142/151 | 6/0/0 |
| native 1 fresh | 12 | 1,718/1,970 → 1,214/1,451 | 171 → 143 | 122/125 → 117/119 | 66.0/78.6 → 2.9/4.0 | 192/201 → 168/204 | 6/0/0 |
| native 1 returning | 12 | 1,666/1,905 → 1,169/1,338 | 168 → 108 | 122/126 → 117/119 | 66.2/79.9 → 3.0/4.3 | 194/204 → 194/204 | 6/0/0 |
| native 2 fresh | 24 | 1,706/1,956 → 1,216/1,401 | 159 → 131 | 126/137 → 122/130 | 131.7/163.4 → 7.8/10.7 | 193/206 → 169/209 | 6/0/0 |
| native 2 returning | 24 | 1,668/1,901 → 1,162/1,337 | 160 → 107 | 126/136 → 121/130 | 130.9/161.7 → 7.4/11.0 | 193/208 → 193/206 | 6/0/0 |
| native 4 fresh | 48 | 1,691/1,963 → 1,224/1,402 | 153 → 130 | 142/165 → 134/153 | 255.4/413.3 → 10.4/15.2 | 191/203 → 193/203 | 6/0/0 |
| native 4 returning | 48 | 1,670/1,905 → 1,172/1,349 | 160 → 108 | 142/165 → 134/155 | 255.4/350.9 → 10.1/14.2 | 169/204 → 192/203 | 6/0/0 |
| chrome 1 fresh | 12 | 3,181/12,167 → 2,037/11,625 | 2,648 → 2,810 | 122/126 → 117/120 | 70.4/89.1 → 4.8/9.0 | 276/367 → 278/316 | 5/0/1 |
| chrome 1 returning | 12 | 2,895/3,213 → 1,667/1,980 | 232 → 201 | 122/126 → 117/120 | 68.8/78.4 → 6.3/9.9 | 247/310 → 246/312 | 6/0/0 |
| chrome 2 fresh | 24 | 2,947/3,626 → 1,852/2,562 | 319 → 355 | 127/139 → 122/132 | 136.9/169.6 → 11.7/15.6 | 246/315 → 247/315 | 6/0/0 |
| chrome 2 returning | 24 | 2,916/3,228 → 1,643/1,953 | 245 → 207 | 126/139 → 122/133 | 136.2/170.9 → 12.7/21.2 | 244/312 → 247/311 | 6/0/0 |
| chrome 4 fresh | 48 | 2,996/3,638 → 2,095/2,652 | 334 → 374 | 144/171 → 136/160 | 275.4/361.1 → 27.7/36.5 | 246/317 → 246/315 | 6/0/0 |
| chrome 4 returning | 48 | 2,896/3,233 → 1,675/1,990 | 228 → 212 | 146/172 → 135/159 | 276.1/331.5 → 26.4/40.9 | 246/313 → 247/314 | 6/0/0 |

### Text and first screenshot

Each desktop makes one explicit view(0) call after its warm actions. It is the first screenshot for the connected worker. Native and Chrome traces first query the window list and the accessibility tree. Timings are p50/p95 in ms. The last three columns show the median component and whole-pool PSS after the trace in MiB. The idle worker can defer loading image libraries until this call.

| Work, count and profile | Calls each per arm | Windows | Tree | View | Fronts | Workers | Whole |
|---|---:|---:|---:|---:|---:|---:|---:|
| idle 1 fresh | 12 | — | — | 47.1/56.4 → 57.0/65.7 | 40.97 → 1.02 | 25.4 → 19.6 | 157.4 → 105.8 |
| idle 1 returning | 12 | — | — | 45.0/53.0 → 52.3/61.3 | 40.96 → 1.02 | 25.4 → 19.6 | 157.3 → 105.8 |
| idle 2 fresh | 24 | — | — | 45.5/54.7 → 51.6/64.0 | 79.93 → 1.39 | 46.7 → 38.2 | 276.4 → 177.8 |
| idle 2 returning | 24 | — | — | 45.3/55.5 → 53.0/63.2 | 79.89 → 1.39 | 46.7 → 38.1 | 276.4 → 177.8 |
| idle 4 fresh | 48 | — | — | 45.1/53.9 → 50.7/64.1 | 156.42 → 2.12 | 88.4 → 74.5 | 509.4 → 318.6 |
| idle 4 returning | 48 | — | — | 44.7/54.7 → 52.8/62.9 | 156.33 → 2.12 | 88.4 → 74.4 | 509.2 → 318.5 |
| native 1 fresh | 12 | 20.3/24.2 → 15.9/18.8 | 74.4/89.4 → 51.7/61.3 | 47.2/55.6 → 41.0/49.9 | 41.03 → 1.05 | 25.5 → 26.1 | 174.9 → 135.6 |
| native 1 returning | 12 | 20.4/24.6 → 16.0/19.6 | 74.3/89.6 → 51.1/61.0 | 45.9/55.5 → 41.7/48.9 | 41.04 → 1.05 | 25.4 → 26.0 | 174.9 → 135.7 |
| native 2 fresh | 24 | 20.3/25.1 → 15.6/19.3 | 73.9/91.4 → 50.5/61.5 | 47.9/57.5 → 41.9/50.4 | 80.05 → 1.45 | 46.7 → 48.0 | 308.6 → 230.9 |
| native 2 returning | 24 | 19.8/24.7 → 16.0/19.2 | 70.5/88.2 → 50.9/61.8 | 45.2/56.8 → 42.2/50.3 | 80.06 → 1.44 | 46.8 → 48.0 | 308.6 → 231.0 |
| native 4 fresh | 48 | 19.7/24.9 → 15.9/19.3 | 70.4/88.8 → 49.1/61.9 | 44.6/56.7 → 41.7/50.7 | 156.70 → 2.22 | 88.6 → 90.8 | 570.5 → 417.6 |
| native 4 returning | 48 | 19.7/24.8 → 16.3/19.3 | 71.4/88.4 → 50.6/61.8 | 45.5/56.9 → 41.9/50.3 | 156.71 → 2.22 | 88.6 → 90.8 | 570.1 → 417.7 |
| chrome 1 fresh | 12 | 20.0/25.5 → 16.4/19.7 | 99.6/128.9 → 81.5/107.3 | 49.1/59.4 → 42.3/51.0 | 41.13 → 1.06 | 37.1 → 37.6 | 682.6 → 643.1 |
| chrome 1 returning | 12 | 20.9/26.2 → 16.3/19.6 | 100.6/130.0 → 83.7/108.0 | 48.4/58.5 → 42.4/51.9 | 41.13 → 1.07 | 37.1 → 37.6 | 652.4 → 612.2 |
| chrome 2 fresh | 24 | 20.3/25.4 → 15.6/20.0 | 100.4/129.1 → 83.8/108.0 | 50.2/60.6 → 44.5/54.3 | 80.21 → 1.49 | 69.5 → 70.7 | 1,049.8 → 972.5 |
| chrome 2 returning | 24 | 20.0/25.5 → 15.9/19.7 | 100.7/130.2 → 82.5/108.0 | 49.2/59.9 → 43.9/52.6 | 80.22 → 1.49 | 69.5 → 70.7 | 1,003.7 → 926.6 |
| chrome 4 fresh | 48 | 20.5/25.5 → 16.5/19.8 | 99.6/130.9 → 83.4/108.0 | 49.9/60.5 → 43.6/52.2 | 156.97 → 2.32 | 133.5 → 135.8 | 1,764.9 → 1,617.5 |
| chrome 4 returning | 48 | 20.8/26.0 → 16.2/20.1 | 100.2/130.3 → 83.6/108.3 | 49.0/60.2 → 42.7/52.7 | 157.01 → 2.33 | 133.5 → 135.8 | 1,686.2 → 1,537.7 |

### Installed browser and display costs

One simple Chrome page per desktop in the base comparison. Process counts, component PSS in MiB and host counters are pool medians. The host columns measure the whole VM and can include other activity. The host swap change is independent of process SwapPss.

| Work, count and profile | Chrome | Playwright | Display | Processes | Chrome processes | Host PSI some µs | Available MiB | Swap Δ MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| chrome 1 fresh | 404.7 → 403.9 | 109.7 → 109.4 | 68.6 → 68.7 | 38.0 → 38.0 | 16.0 → 16.0 | 0 → 0 | 14,472 → 14,523 | 0 → 0 |
| chrome 1 returning | 373.8 → 373.4 | 109.8 → 109.5 | 68.6 → 68.7 | 34.0 → 34.0 | 12.0 → 12.0 | 0 → 0 | 14,518 → 14,561 | 0 → 0 |
| chrome 2 fresh | 578.6 → 589.9 | 169.6 → 168.7 | 116.8 → 117.0 | 73.0 → 74.0 | 31.0 → 32.0 | 0 → 1 | 14,094 → 14,153 | 0 → 0 |
| chrome 2 returning | 532.9 → 532.1 | 170.0 → 169.1 | 117.0 → 117.1 | 66.0 → 66.0 | 24.0 → 24.0 | 0 → 0 | 14,162 → 14,236 | 0 → 0 |
| chrome 4 fresh | 914.1 → 930.3 | 288.1 → 287.2 | 212.5 → 212.6 | 143.0 → 144.0 | 61.0 → 62.0 | 0 → 0 | 13,312 → 13,433 | 0 → 0 |
| chrome 4 returning | 830.6 → 839.5 | 289.5 → 288.6 | 212.6 → 212.6 | 130.0 → 130.0 | 48.0 → 48.0 | 0 → 0 | 13,453 → 13,573 | 0 → 0 |

### First Chrome use on each comparison VM

The base comparison opens one fresh Chrome desktop after the nonbrowser cases. Each VM has four such fresh starts, one per arm cycle. Only the first uses Chrome before the other arm has launched it. The table keeps its measured latency, user-slice I/O pressure time and major page faults. The last two columns show medians for the remaining fresh starts of each arm on that VM. They illustrate the order effect and have unequal counts. Every first use remains in the comparison above. I/O stalls can overlap other work and cannot be subtracted as a correction.

| VM run | First | Cold ms | Activation ms | I/O some ms | Major faults | Later A ms | Later B ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 49055158942 | B | 11,625 | 474 | 7,998 | 2,892 | 2,693 | 1,556 |
| 49055161184 | A | 12,167 | 487 | 7,164 | 2,895 | 2,729 | 1,560 |
| 49055163546 | B | 2,598 | 646 | 393 | 2,874 | 3,292 | 2,222 |
| 49055516096 | A | 4,105 | 648 | 1,128 | 2,884 | 3,271 | 2,077 |
| 49055518277 | B | 2,113 | 474 | 467 | 2,154 | 2,783 | 1,648 |
| 49055520338 | A | 3,467 | 620 | 459 | 2,871 | 3,093 | 2,036 |

### CPU seconds, peaks and disk

Each value is the pool median. Idle covers eight seconds after a six-second settle. Trace includes the six warm calls, text checks and a screenshot. Whole lifecycle includes start, verification, idle, queue or handoff when applicable, and cleanup. The user slice includes the manager, shared services, browser children and short-lived helpers. Direct CPU is an attribution estimate from observed process and waited-child counters. See the [accounting rules](verification.md#reproduce-the-resource-comparison). Peak is growth of the user-slice high-water mark in MiB. Disk is the net allocation change after stop in MiB.

| Work, count and profile | Start | Idle | Direct idle | Trace | Direct trace | Lifecycle | Peak growth | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 0.99 → 0.86 | 0.003 → 0.004 | 0 → 0 | — | — | 1.23 → 1.05 | 75.3 → 69.8 | 0.1 → 0.1 |
| bare 1 returning | 0.80 → 0.78 | 0.004 → 0.004 | 0 → 0 | — | — | 1.03 → 0.97 | 74.9 → 69.3 | 0.0 → 0.0 |
| bare 2 fresh | 1.73 → 1.63 | 0.004 → 0.004 | 0 → 0 | — | — | 2.18 → 2.00 | 136.9 → 125.2 | 0.3 → 0.3 |
| bare 2 returning | 1.62 → 1.55 | 0.004 → 0.004 | 0 → 0 | — | — | 2.07 → 1.92 | 135.7 → 124.4 | 0.0 → 0.0 |
| bare 4 fresh | 3.46 → 3.28 | 0.006 → 0.005 | 0 → 0 | — | — | 4.34 → 4.08 | 260.4 → 236.0 | 0.6 → 0.6 |
| bare 4 returning | 3.27 → 3.11 | 0.006 → 0.006 | 0 → 0 | — | — | 4.14 → 3.86 | 257.5 → 234.5 | 0.0 → 0.0 |
| idle 1 fresh | 1.22 → 0.83 | 0.003 → 0.003 | 0 → 0 | 0.161 → 0.141 | 0.138 → 0.119 | 1.69 → 1.17 | 124.0 → 77.2 | 0.1 → 0.1 |
| idle 1 returning | 1.18 → 0.79 | 0.003 → 0.004 | 0 → 0 | 0.162 → 0.141 | 0.144 → 0.123 | 1.64 → 1.12 | 123.1 → 76.5 | 0 → 0 |
| idle 2 fresh | 2.44 → 1.64 | 0.004 → 0.004 | 0 → 0 | 0.317 → 0.277 | 0.287 → 0.236 | 3.37 → 2.29 | 243.0 → 150.7 | 0.2 → 0.2 |
| idle 2 returning | 2.40 → 1.56 | 0.004 → 0.004 | 0 → 0 | 0.320 → 0.274 | 0.284 → 0.240 | 3.28 → 2.20 | 247.0 → 155.1 | 0 → 0 |
| idle 4 fresh | 4.80 → 3.36 | 0.006 → 0.005 | 0 → 0 | 0.627 → 0.544 | 0.558 → 0.471 | 6.63 → 4.65 | 484.2 → 298.8 | 0.5 → 0.5 |
| idle 4 returning | 4.73 → 3.09 | 0.006 → 0.006 | 0 → 0 | 0.633 → 0.564 | 0.571 → 0.498 | 6.50 → 4.45 | 489.6 → 305.3 | 0 → 0 |
| native 1 fresh | 1.50 → 1.12 | 0.010 → 0.010 | 0 → 0 | 0.299 → 0.226 | 0.240 → 0.175 | 2.57 → 2.04 | 163.7 → 127.0 | 0.1 → 0.1 |
| native 1 returning | 1.43 → 1.09 | 0.010 → 0.010 | 0 → 0 | 0.297 → 0.228 | 0.246 → 0.180 | 2.51 → 2.03 | 163.0 → 126.3 | 0.0 → 0.0 |
| native 2 fresh | 3.01 → 2.25 | 0.015 → 0.015 | 0 → 0 | 0.577 → 0.445 | 0.470 → 0.345 | 5.43 → 4.28 | 277.0 → 203.1 | 0.2 → 0.2 |
| native 2 returning | 2.93 → 2.15 | 0.015 → 0.016 | 0 → 0 | 0.561 → 0.453 | 0.463 → 0.350 | 5.30 → 4.21 | 276.5 → 201.9 | 0 → 0 |
| native 4 fresh | 5.99 → 4.60 | 0.019 → 0.023 | 0 → 0 | 1.105 → 0.887 | 0.893 → 0.684 | 8.37 → 6.58 | 549.7 → 399.7 | 0.5 → 0.5 |
| native 4 returning | 5.79 → 4.42 | 0.019 → 0.022 | 0 → 0 | 1.123 → 0.908 | 0.918 → 0.694 | 8.24 → 6.43 | 541.3 → 400.3 | 0 → 0 |
| chrome 1 fresh | 3.10 → 2.73 | 0.037 → 0.036 | 0 → 0 | 0.387 → 0.311 | 0.274 → 0.204 | 4.85 → 4.38 | 412.5 → 374.6 | 7.2 → 7.2 |
| chrome 1 returning | 2.76 → 2.58 | 0.032 → 0.033 | 0 → 0 | 0.388 → 0.315 | 0.271 → 0.200 | 3.74 → 3.40 | 373.7 → 336.7 | 0.1 → 0.1 |
| chrome 2 fresh | 6.73 → 6.04 | 0.081 → 0.072 | 0 → 0 | 0.775 → 0.632 | 0.537 → 0.399 | 9.31 → 8.78 | 807.9 → 736.6 | 14.4 → 14.4 |
| chrome 2 returning | 5.85 → 5.10 | 0.063 → 0.067 | 0 → 0 | 0.746 → 0.620 | 0.528 → 0.398 | 7.65 → 6.75 | 731.7 → 657.6 | 0.2 → 0.2 |
| chrome 4 fresh | 14.81 → 13.80 | 0.173 → 0.161 | 0 → 0 | 1.517 → 1.280 | 1.072 → 0.804 | 19.26 → 17.98 | 1,598.1 → 1,456.6 | 28.8 → 28.8 |
| chrome 4 returning | 11.59 → 10.41 | 0.107 → 0.107 | 0 → 0 | 1.524 → 1.236 | 1.063 → 0.793 | 15.16 → 13.59 | 1,444.8 → 1,302.3 | 0.4 → 0.4 |

### Queued admission and human takeover

Queue tests add a third request with two occupied slots. Time includes deliberately retiring one client. The other desktop must retain its verified content. Handoff tests on one native desktop measure the listener, the parked session and the first confirmed response after explicit release. The external viewer is tested separately. Time cells give p50/p95 in ms.

| Profile | Trials each per arm | Queue | Free to ready | Handoff | Release | Parked MiB | Parked CPU s / 8 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| fresh | 12 | 923/1,109 → 840/1,037 | 613/746 → 597/730 | 335/366 → 305/372 | 80/91 → 75/86 | 202.4 → 163.2 | 0.009 → 0.010 |
| returning | 12 | 920/1,118 → 843/1,037 | 607/750 → 598/734 | 311/356 → 301/346 | 79/88 → 77/84 | 202.3 → 163.2 | 0.010 → 0.009 |

### Three-tab Chrome with Playwright

The local catalog requires a receipt, CSV, iframe interaction, saved edits and a rendered canvas. Cold time covers a verified initial download and three usable tabs. Each web trace performs four orders per desktop. Pressure traces use two desktops and 16 orders each. Endurance uses two desktops and 97 orders each over at least 32 minutes. Settled and active are whole PSS before and after the trace. Retained follows 30 seconds of quiet. All memory columns are in MiB.

| Case | Pools per arm | Settled | Active | Active SD | Retained | Active + SwapPss | Slice peak | Active lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 12 | 770.8 → 721.3 | 814.6 → 769.5 | 5.2 → 7.6 | 757.5 → 709.6 | 814.6 → 769.5 | 1,712.1 → 1,672.1 | 6/0/0 |
| 1 returning | 12 | 744.2 → 696.3 | 792.3 → 745.1 | 4.6 → 5.0 | 736.7 → 691.8 | 792.3 → 745.1 | 1,698.6 → 1,659.9 | 6/0/0 |
| 2 fresh | 12 | 1,214.4 → 1,134.1 | 1,293.2 → 1,196.1 | 4.9 → 7.2 | 1,191.5 → 1,095.5 | 1,293.2 → 1,196.1 | 2,239.7 → 2,158.1 | 6/0/0 |
| 2 returning | 12 | 1,176.1 → 1,084.2 | 1,257.9 → 1,163.9 | 6.1 → 17.6 | 1,150.5 → 1,057.1 | 1,257.9 → 1,163.9 | 2,201.0 → 2,116.2 | 6/0/0 |
| 4 fresh | 12 | 2,092.1 → 1,927.6 | 2,234.3 → 2,050.0 | 17.4 → 12.5 | 2,048.5 → 1,861.9 | 2,234.3 → 2,050.0 | 3,265.5 → 3,098.2 | 6/0/0 |
| 4 returning | 12 | 2,027.3 → 1,852.1 | 2,185.8 → 2,008.5 | 14.6 → 10.2 | 1,973.1 → 1,788.6 | 2,185.8 → 2,008.5 | 3,211.2 → 3,038.2 | 6/0/0 |
| endurance | 2 | 1,212.2 → 1,128.5 | 1,262.6 → 1,188.2 | 7.0 → 5.9 | 1,235.8 → 1,158.0 | 1,262.6 → 1,188.2 | 2,078.4 → 1,990.1 | 2/0/0 |
| pressure | 4 | 771.8 → 774.8 | 933.5 → 797.4 | 81.9 → 64.7 | 850.2 → 744.7 | 1,280.8 → 1,139.9 | 1,937.3 → 1,940.1 | 2/0/0 |
| budget | 8 | 1,068.1 → 1,048.2 | 1,080.1 → 1,074.2 | 4.6 → 21.6 | 1,077.0 → 999.4 | 1,080.1 → 1,074.2 | 2,044.7 → 1,963.6 | 4/0/0 |
| reclaim | 6 | 1,076.8 → 988.1 | 1,099.2 → 1,015.3 | 5.3 → 3.3 | 1,067.1 → 1,000.8 | 1,099.2 → 1,015.3 | 2,044.0 → 1,963.1 | 3/0/0 |

Active components and process counts are pool medians. The display column includes TigerVNC and the main XFCE processes. A fractional count is a median of integer counts. Disk is net allocation after shutdown in MiB.

| Case | OwnDesk | Display | Chrome | Node driver | Processes | Chrome processes | Renderers | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 94.6 → 47.3 | 68.4 → 68.4 | 531.0 → 531.7 | 109.9 → 109.7 | 41.0 → 41.0 | 19.0 → 19.0 | 9.0 → 9.0 | 7.3 → 7.3 |
| 1 returning | 94.7 → 47.3 | 68.5 → 68.4 | 507.0 → 507.1 | 109.7 → 109.7 | 37.0 → 37.0 | 15.0 → 15.0 | 5.0 → 5.0 | 0.1 → 0.1 |
| 2 fresh | 182.3 → 89.0 | 116.7 → 116.7 | 807.8 → 803.4 | 169.3 → 169.5 | 79.0 → 79.0 | 37.0 → 37.0 | 17.0 → 17.0 | 14.5 → 14.5 |
| 2 returning | 182.2 → 89.0 | 116.8 → 116.8 | 774.5 → 771.4 | 169.8 → 169.9 | 72.0 → 72.0 | 30.0 → 30.0 | 10.0 → 10.0 | 0.3 → 0.3 |
| 4 fresh | 347.3 → 171.1 | 212.8 → 212.7 | 1,355.5 → 1,351.9 | 289.1 → 288.7 | 154.0 → 154.0 | 72.0 → 72.0 | 32.0 → 32.0 | 29.1 → 29.1 |
| 4 returning | 354.8 → 170.8 | 212.6 → 212.6 | 1,303.7 → 1,310.2 | 289.4 → 289.0 | 142.0 → 142.0 | 60.0 → 60.0 | 20.0 → 20.0 | 0.7 → 0.6 |
| endurance | 171.1 → 89.2 | 116.8 → 117.1 | 787.7 → 794.8 | 170.2 → 170.4 | 82.0 → 82.0 | 40.0 → 40.0 | 16.0 → 16.0 | 60.7 → 60.7 |
| pressure | 142.2 → 63.6 | 44.5 → 42.0 | 636.7 → 583.7 | 101.3 → 98.5 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 14.6 → 14.6 |
| budget | 182.3 → 89.0 | 111.8 → 111.2 | 601.5 → 688.5 | 168.9 → 168.7 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 32.1 → 14.7 |
| reclaim | 182.3 → 89.0 | 109.9 → 110.7 | 625.0 → 629.0 | 168.6 → 169.2 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 37.3 → 14.7 |

Times are p50/p95 in milliseconds and CPU is median seconds. Individual order timings include the requested operations on one desktop. The controller separately checks saved state and the final rendering. Lifetime CPU includes initialization and shutdown. The endurance interval includes the scheduled gaps.

| Case | Cold | Orders per arm | Order | Order SD | Trace CPU | Direct trace CPU | Lifetime CPU | Stop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 3,820/13,803 → 2,314/10,140 | 48 | 376/496 → 353/530 | 72 → 74 | 1.63 → 1.64 | 0.18 → 0.18 | 7.47 → 7.08 | 388/456 → 369/555 |
| 1 returning | 3,264/3,842 → 2,134/2,729 | 48 | 364/463 → 357/472 | 46 → 48 | 1.62 → 1.61 | 0.18 → 0.17 | 6.43 → 6.08 | 357/447 → 327/451 |
| 2 fresh | 3,256/4,034 → 2,462/3,368 | 96 | 482/622 → 469/624 | 75 → 70 | 3.35 → 3.34 | 0.37 → 0.35 | 14.74 → 14.21 | 361/449 → 360/444 |
| 2 returning | 3,289/3,795 → 2,134/2,710 | 96 | 483/603 → 470/619 | 69 → 70 | 3.38 → 3.38 | 0.36 → 0.36 | 12.99 → 12.04 | 359/437 → 356/437 |
| 4 fresh | 3,357/3,996 → 2,623/3,346 | 192 | 856/1,177 → 842/1,109 | 156 → 139 | 7.39 → 7.26 | 0.76 → 0.72 | 30.66 → 29.22 | 360/451 → 362/455 |
| 4 returning | 3,268/3,873 → 2,179/2,782 | 192 | 842/1,149 → 816/1,148 | 152 → 146 | 7.22 → 7.18 | 0.75 → 0.73 | 26.87 → 25.10 | 359/454 → 361/453 |
| endurance | 3,942/4,393 → 3,320/10,429 | 388 | 519/566 → 507/570 | 31 → 37 | 97.92 → 95.91 | 7.01 → 5.59 | 112.14 → 109.38 | 438/460 → 433/439 |
| pressure | 3,091/18,403 → 2,196/2,541 | 128 | 399/632 → 393/697 | 76 → 89 | 10.74 → 10.85 | 0.85 → 0.77 | 22.35 → 21.34 | 342/388 → 342/394 |
| budget | 3,588/9,317 → 2,561/15,829 | 256 | 2,670/9,504 → 504/4,505 | 2,601 → 1,424 | 44.83 → 19.20 | 1.11 → 0.89 | 64.78 → 31.40 | 440/1,148 → 400/2,744 |
| reclaim | 3,899/14,982 → 2,966/17,325 | 192 | 3,218/8,853 → 1,634/5,805 | 2,461 → 1,807 | 50.32 → 38.53 | 1.14 → 1.00 | 70.56 → 54.25 | 447/860 → 454/660 |

### Memory pressure

MemoryHigh is a reclaim threshold. The 840 MiB case permits swap. The 1,000 MiB case includes the supervisors in the desktop slice. The 920 MiB case excludes them from that slice. Both latter cases set the slice swap limit to zero. Whole PSS still includes those processes. Pressure applies after launch. The table reports medians of the per-trace deltas, sampled swap maximum and available host memory at settle. PSI is pressure stall time. Some and full periods overlap.

| Case and MiB | Swap MiB | High events | Some s | Full s | Major faults | Host some s | Available MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| pressure 840 | 368.2 → 348.5 | 597 → 626 | 0.308 → 0.423 | 0.277 → 0.378 | 39,206 → 40,889 | 0.271 → 0.386 | 13,848 → 13,835 |
| budget 1000 | 0 → 0 | 46,213 → 9,059 | 18.131 → 3.667 | 17.008 → 3.319 | 234,723 → 46,708 | 17.760 → 3.562 | 13,918 → 13,942 |
| reclaim 920 | 0 → 0 | 54,302 → 31,248 | 18.182 → 11.266 | 16.949 → 10.332 | 253,257 → 152,377 | 17.673 → 10.325 | 13,849 → 13,907 |

### Simultaneous first input

The event count includes every recorded row, even from a failed or partial VM. Timings are p50/p95 for correct inputs on complete series only. The CPU figure is the median for a simultaneous group. Each group must produce one trusted insertion in the intended foreground tab per desktop, with the prior editor untouched. A failed setup can leave planned rows missing.

| Plan | Desktops and profile | A correct | B correct | Timed A / B | A ms | B ms | Series CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| first | 1 alone fresh | 8/8 | 8/8 | 8 / 8 | 2,713/13,537 | 2,059/13,049 | 2.77 → 2.80 |
| first | 1 alone returning | 8/8 | 8/8 | 8 / 8 | 2,525/2,814 | 1,591/1,953 | 2.38 → 2.40 |
| first | 1 editor fresh | 8/8 | 8/8 | 8 / 8 | 2,995/3,322 | 2,023/2,456 | 2.90 → 2.90 |
| first | 1 editor returning | 8/8 | 8/8 | 8 / 8 | 2,976/3,306 | 1,865/2,241 | 2.67 → 2.64 |
| first | 2 alone fresh | 16/16 | 16/16 | 16 / 16 | 3,064/3,954 | 2,851/3,628 | 5.59 → 5.55 |
| first | 2 alone returning | 16/16 | 16/16 | 16 / 16 | 2,904/3,715 | 2,556/3,245 | 4.96 → 4.98 |
| first | 2 editor fresh | 16/16 | 16/16 | 16 / 16 | 3,575/4,424 | 3,134/3,937 | 6.11 → 5.98 |
| first | 2 editor returning | 16/16 | 16/16 | 16 / 16 | 3,466/4,102 | 2,861/3,621 | 5.53 → 5.41 |
| first | 4 alone fresh | 32/32 | 32/32 | 32 / 32 | 5,522/7,566 | 5,716/7,556 | 11.80 → 11.69 |
| first | 4 alone returning | 32/32 | 32/32 | 32 / 32 | 5,336/6,893 | 5,282/6,684 | 10.58 → 10.67 |
| first | 4 editor fresh | 32/32 | 32/32 | 32 / 32 | 6,315/8,275 | 6,240/8,504 | 12.89 → 12.88 |
| first | 4 editor returning | 32/32 | 32/32 | 32 / 32 | 5,846/7,549 | 5,699/7,769 | 11.81 → 11.57 |
| first-pressure | 1 alone fresh | 8/8 | 8/8 | 8 / 8 | 3,125/12,798 | 3,217/17,169 | 2.87 → 2.88 |
| first-pressure | 1 alone returning | 8/8 | 8/8 | 8 / 8 | 3,388/3,631 | 3,305/3,554 | 2.68 → 2.73 |
| first-pressure | 1 editor fresh | 8/8 | 8/8 | 8 / 8 | 3,802/3,981 | 3,603/3,775 | 3.21 → 3.27 |
| first-pressure | 1 editor returning | 8/8 | 8/8 | 8 / 8 | 3,478/3,967 | 3,248/3,659 | 2.88 → 2.91 |
| first-pressure | 2 alone fresh | 16/16 | 16/16 | 16 / 16 | 3,860/4,178 | 3,292/4,049 | 5.54 → 5.62 |
| first-pressure | 2 alone returning | 16/16 | 16/16 | 16 / 16 | 3,871/4,180 | 3,693/3,828 | 5.00 → 5.11 |
| first-pressure | 2 editor fresh | 16/16 | 16/16 | 16 / 16 | 4,414/4,868 | 3,901/4,071 | 6.11 → 6.12 |
| first-pressure | 2 editor returning | 16/16 | 16/16 | 16 / 16 | 4,733/4,873 | 3,807/3,969 | 5.44 → 5.53 |
| first-pressure | 4 alone fresh | 32/32 | 32/32 | 32 / 32 | 6,388/7,389 | 6,385/9,290 | 12.00 → 12.13 |
| first-pressure | 4 alone returning | 32/32 | 32/32 | 32 / 32 | 6,000/7,118 | 5,658/6,764 | 10.03 → 10.16 |
| first-pressure | 4 editor fresh | 29/32 | 32/32 | 29 / 32 | 7,226/8,388 | 6,500/8,885 | 12.94 → 12.52 |
| first-pressure | 4 editor returning | 29/32 | 32/32 | 29 / 32 | 5,989/7,619 | 5,821/6,850 | 11.40 → 10.64 |

### Separate four-desktop diagnostics

Two full minutes after sending the same key to all four displays together. Each arm must return four correct acknowledgments. CPU is in seconds. Final PSS is in MiB. Timer indicates whether the reaper fired during minute two. The diagnostic includes extra instrumentation. No timing samples from this job enter the main comparison.

| Run | Build | Workload | First min | Second min | Total | Direct min 2 | App min 2 | Timer | End PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49056191064 | 3850c0f | native | 0.068 | 0.027 | 0.095 | 0 | 0 | 0 | 547.8 |
| 49056191064 | 3850c0f | chrome | 0.876 | 1.619 | 2.495 | 0 | 1.320 | 1 | 1,672.5 |
| 49056191064 | e99abd9 | native | 0.060 | 0.138 | 0.198 | 0 | 0 | 1 | 397.1 |
| 49056191064 | e99abd9 | chrome | 0.867 | 1.789 | 2.657 | 0 | 1.471 | 1 | 1,536.2 |
| 49056193358 | e99abd9 | native | 0.070 | 0.029 | 0.098 | 0 | 0 | 0 | 396.5 |
| 49056193358 | e99abd9 | chrome | 0.957 | 1.775 | 2.732 | 0 | 1.466 | 1 | 1,530.3 |
| 49056193358 | 3850c0f | native | 0.067 | 0.135 | 0.202 | 0 | 0 | 1 | 548.7 |
| 49056193358 | 3850c0f | chrome | 1.644 | 1.082 | 2.726 | 0 | 0.755 | 1 | 1,677.2 |

Five low-entropy and five high-entropy screenshots on each default connection. Medians of wall time and retained PSS change relative to the start of each class are shown for each class. The last columns cover total allocated MiB in the separate four-profile disk probe after the first and fourth stops.

| Run | Build | Flat ms | Front Δ MiB | Worker Δ MiB | Detailed ms | Front Δ MiB | Worker Δ MiB | Disk 1 | Disk 4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49056191064 | 3850c0f | 24.82 | 0.10 | 1.27 | 223.73 | 8.12 | 6.90 | 28.75 | 29.33 |
| 49056191064 | e99abd9 | 19.64 | 0.04 | 1.58 | 189.61 | 0.12 | 2.93 | 28.75 | 29.33 |
| 49056193358 | e99abd9 | 20.61 | 0.04 | 1.59 | 197.91 | 0.12 | 2.93 | 28.75 | 29.23 |
| 49056193358 | 3850c0f | 24.73 | 0.13 | 1.26 | 224.52 | 8.13 | 6.90 | 28.75 | 29.23 |

## Failed and incomplete workflows

Follow a run number to the retained job diagnostics. These contain the last numeric events and source locations only. The row count column gives recorded observations / planned observations. The missing count includes any records lost before writing, even when a job started. Complete first-input series with misses include the corresponding misses. The other incomplete or failed jobs supply no pooled performance estimate.

| Run | Control | Plan | First | Rows | Included | Evidence |
|---|---:|---:|---:|---:|---:|---:|
| [49055669101](evidence/round2/failures/49055669101-profile.txt) | main | profile | B | 1/2 | no | A process outside measured groups |
| [49058744698](evidence/round2/failures/49058744698-pressure.txt) | main | pressure | A | 1/4 | no | A teardown AssertionError, 32 order times, 78.6 s, X11 files remained |
| [49058746739](evidence/round2/failures/49058746739-pressure.txt) | main | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 71.2 s, X11 files remained |
| [49058748890](evidence/round2/failures/49058748890-pressure.txt) | main | pressure | A | 1/4 | no | A teardown AssertionError, 32 order times, 75.6 s, X11 files remained |
| [49058751687](evidence/round2/failures/49058751687-pressure.txt) | main | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 74.3 s, X11 files remained |
| [49060228099](evidence/round2/failures/49060228099-reclaim.txt) | main | reclaim | A | 1/4 | no | A trace AssertionError, 0 order times, 132.4 s |
| [49060230164](evidence/round2/failures/49060230164-reclaim.txt) | main | reclaim | B | 2/4 | no | A trace AssertionError, 0 order times, 127.2 s |
| [49060232399](evidence/round2/failures/49060232399-reclaim.txt) | main | reclaim | A | 1/4 | no | A trace AssertionError, 0 order times, 130.9 s |
| [49060234426](evidence/round2/failures/49060234426-reclaim.txt) | main | reclaim | B | 4/4 | no | A trace AssertionError, 0 order times, 128.0 s |
| [49059558579](evidence/round2/failures/49059558579-budget.txt) | main | budget | A | 1/4 | no | A trace AssertionError, 0 order times, 130.4 s |
| [49059560637](evidence/round2/failures/49059560637-budget.txt) | main | budget | B | 2/4 | no | A trace AssertionError, 0 order times, 127.8 s |
| [49059562636](evidence/round2/failures/49059562636-budget.txt) | main | budget | A | 1/4 | no | A trace AssertionError, 0 order times, 139.8 s |
| [49059564608](evidence/round2/failures/49059564608-budget.txt) | main | budget | B | 2/4 | no | A trace AssertionError, 18 order times, 235.5 s |
| [49060842195](evidence/round2/failures/49060842195-first-pressure.txt) | main | first-pressure | A | 94/112 | no | A missed 2/38, A missing 18 |
| [49060846101](evidence/round2/failures/49060846101-first-pressure.txt) | main | first-pressure | A | 85/112 | no | A missed 1/29, A missing 27 |
| [49059067342](evidence/round2/failures/49059067342-pressure.txt) | optimized | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 65.8 s, X11 files remained |
| [49059072182](evidence/round2/failures/49059072182-pressure.txt) | optimized | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 65.5 s, X11 files remained |
| [49060407943](evidence/round2/failures/49060407943-reclaim.txt) | optimized | reclaim | B | 4/4 | no | A teardown AssertionError, 32 order times, 75.3 s, X11 files remained |
| [49060999873](evidence/round2/failures/49060999873-first-pressure.txt) | optimized | first-pressure | B | 112/112 | yes | A missed 1/56 |
| [49061002341](evidence/round2/failures/49061002341-first-pressure.txt) | optimized | first-pressure | A | 112/112 | yes | A missed 3/56 |
| [49061004771](evidence/round2/failures/49061004771-first-pressure.txt) | optimized | first-pressure | B | 112/112 | yes | A missed 2/56 |

Individual traces from rejected pressure pairs are shown below solely to identify the point of failure. Missing measurements stay blank or use a dash. Last PSS may precede a failure by many seconds. The maximum swap is the largest value actually sampled at checkpoints in the desktop cgroup. SwapPss and whole PSS are separate process measures. A completed trace on a rejected VM contributes no matched speedup.

| Run | Control | Plan | Arm | Round | Order times | Phase | Last PSS MiB | Peak swap sample MiB | Elapsed s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49058744698 | main | pressure | A | 0 | 32 | teardown | 990.2 | 522.6 | 78.59 |
| 49058746739 | main | pressure | B | 0 | 32 | done | 913.1 | 424.4 | 70.78 |
| 49058746739 | main | pressure | A | 1 | 32 | teardown | 969.7 | 547.7 | 71.16 |
| 49058748890 | main | pressure | A | 0 | 32 | teardown | 977.8 | 493.9 | 75.59 |
| 49058751687 | main | pressure | B | 0 | 32 | done | 911.1 | 463.3 | 69.66 |
| 49058751687 | main | pressure | A | 1 | 32 | teardown | 961.1 | 554.4 | 74.32 |
| 49060228099 | main | reclaim | A | 0 | 0 | trace | — | — | 132.36 |
| 49060230164 | main | reclaim | B | 0 | 32 | done | 1,003.2 | 0 | 106.05 |
| 49060230164 | main | reclaim | A | 1 | 0 | trace | — | — | 127.23 |
| 49060232399 | main | reclaim | A | 0 | 0 | trace | — | — | 130.91 |
| 49060234426 | main | reclaim | B | 0 | 32 | done | 1,014.7 | 0 | 87.62 |
| 49060234426 | main | reclaim | A | 1 | 32 | done | 1,106.9 | 0 | 328.03 |
| 49060234426 | main | reclaim | B | 2 | 32 | done | 1,005.3 | 0 | 79.82 |
| 49060234426 | main | reclaim | A | 3 | 0 | trace | — | — | 127.96 |
| 49059558579 | main | budget | A | 0 | 0 | trace | — | — | 130.42 |
| 49059560637 | main | budget | B | 0 | 32 | done | 1,017.4 | 0 | 68.98 |
| 49059560637 | main | budget | A | 1 | 0 | trace | — | — | 127.83 |
| 49059562636 | main | budget | A | 0 | 0 | trace | — | — | 139.77 |
| 49059564608 | main | budget | B | 0 | 32 | done | 1,068.3 | 0 | 78.21 |
| 49059564608 | main | budget | A | 1 | 18 | trace | 1,087.3 | 0 | 235.47 |
| 49059067342 | optimized | pressure | B | 0 | 32 | done | 860.5 | 474.1 | 72.86 |
| 49059067342 | optimized | pressure | A | 1 | 32 | teardown | 986.2 | 410.8 | 65.76 |
| 49059072182 | optimized | pressure | B | 0 | 32 | done | 907.6 | 390.1 | 88.76 |
| 49059072182 | optimized | pressure | A | 1 | 32 | teardown | 926.8 | 477.9 | 65.55 |
| 49060407943 | optimized | reclaim | B | 0 | 32 | done | 1,003.6 | 0 | 89.67 |
| 49060407943 | optimized | reclaim | A | 1 | 32 | done | 1,106.9 | 0 | 83.21 |
| 49060407943 | optimized | reclaim | B | 2 | 32 | done | 1,127.6 | 0 | 82.54 |
| 49060407943 | optimized | reclaim | A | 3 | 32 | teardown | 1,241.8 | 0 | 75.34 |

## Runner inventory

Public GitHub-hosted Ubuntu 24.04. Every timed VM assigned the disposable user to two logical CPUs on distinct cores with a two-CPU quota. These virtual machines have more RAM than many laptops. The inventory covers jobs with a recorded runner, including partial ones. The separate instrumented profile artifacts omit this block.

| CPU model | VMs |
|---|---:|
| AMD EPYC 7763 64-Core Processor | 17 |
| AMD EPYC 9V45 96-Core Processor | 10 |
| AMD EPYC 9V74 80-Core Processor | 13 |
| INTEL(R) XEON(R) PLATINUM 8573C | 7 |
| Intel(R) Xeon(R) 6975P-C | 20 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | 1 |

| Component | Recorded versions |
|---|---:|
| google-chrome-stable | 158.0.8127.88-1 |
| kernel | 7.0.0-1018-aws, 7.0.0-1020-azure |
| libgtk-3-0t64:amd64 | 3.24.41-4ubuntu1.3 |
| libreoffice-calc | 4:24.2.7-0ubuntu0.24.04.7 |
| python3 | 3.12.3-0ubuntu2.1 |
| systemd | 255.4-1ubuntu8.19 |
| tigervnc-standalone-server | 1.13.1+dfsg-2build2 |
| xfce4-session | 4.18.3-1build2 |
| xfwm4 | 4.18.0-1build3 |

Recorded host memory 15,702–15,984 MiB. CPU assignments 0 and 1 on 20 VMs, 0 and 2 on 48 VMs.

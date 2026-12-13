# Release measurements

[Return to review](round2.md) · [Reproduce](verification.md#release-candidate) · [Attempts](evidence/round2/attempts.csv) · [Run IDs and record digests](evidence/round2/runs.csv)

Each arrow reads control A → frozen candidate B. Use the paired columns within one section. The two sets ran on different VMs. A dash indicates an unavailable or inapplicable measurement. Each VM alternated the installations and kept the workload and limits fixed. A row reports pooled medians unless labeled otherwise. SD is the sample standard deviation. A p95 from fewer than 20 observations is the maximum. Desktops and repeated inputs on the same VM are correlated. Values are rounded after aggregation. Independent medians need not sum to the median of the whole.

Whole memory includes shared user services and browser children. Direct OwnDesk includes the front, worker, launcher, session and clipboard helpers. The display, apps and Playwright are additional costs. See the [complete accounting definitions](verification.md#reproduce-the-resource-comparison).

[Original main](#original-main) · [Previous optimized release](#previous-optimized-release) · [Failed workflows](#failed-and-incomplete-workflows) · [Runner inventory](#runner-inventory)

## Original main

A is `7235f46117b46d11222d0162d95fe602c10c90d2`. B is `b1ab44bf2ba7a0723cea3ba22642bb6720d38d54`.

The recorded outcomes include failures and partial VMs. Rows are pool samples in compare, trace sessions for the web plans, complete diagnostic arms in profile and individual attempted inputs in first. The matched column counts complete series used for timing, including complete first-input series with missed actions. Missing counts planned rows absent from the log. A rejected measurement or teardown failure can fail CI even with no negative grade in the recorded rows.

| Suite | VMs | CI passed | Matched | A successful / recorded | B successful / recorded | Missing |
|---|---:|---:|---:|---:|---:|---:|
| compare | 6 | 6 | 6 | 288/288 | 288/288 | 0 |
| profile | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| web | 6 | 5 | 5 | 66/66 | 65/66 | 12 |
| pressure | 4 | 3 | 3 | 6/7 | 7/7 | 2 |
| reclaim | 4 | 0 | 0 | 1/5 | 3/3 | 8 |
| budget | 4 | 0 | 0 | 0/4 | 2/2 | 10 |
| endurance | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| first | 4 | 4 | 4 | 224/224 | 224/224 | 0 |
| first-pressure | 4 | 0 | 2 | 115/125 | 224/224 | 99 |

### Settled PSS in MiB

Each row gives the whole pool, the sample SD of that total, the typical single desktop excluding shared services, direct OwnDesk processes across the pool, and components. The last column counts VMs where the candidate's median whole PSS was lower, equal or higher. Each VM contributes two samples per arm per row. The CLI-only workload has no MCP processes.

| Work, count and profile | Pools per arm | Whole | SD | One desktop | OwnDesk | Fronts | Workers | Shared | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 150.9 → 84.9 | 1.1 → 0.5 | 145.3 → 79.3 | 9.1 → 2.9 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 1 returning | 12 | 148.0 → 84.9 | 0.7 → 0.4 | 142.4 → 79.3 | 9.1 → 2.9 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 2 fresh | 12 | 230.9 → 138.0 | 0.5 → 0.5 | 112.6 → 66.2 | 17.8 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 2 returning | 12 | 225.2 → 137.9 | 0.5 → 0.4 | 109.8 → 66.1 | 17.8 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 4 fresh | 12 | 388.3 → 241.4 | 0.4 → 0.2 | 95.6 → 58.9 | 34.7 → 10.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 4 returning | 12 | 376.8 → 241.1 | 0.2 → 0.3 | 92.7 → 58.9 | 34.7 → 10.4 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| idle 1 fresh | 12 | 211.4 → 97.6 | 0.7 → 0.5 | 205.7 → 91.9 | 69.8 → 15.4 | 40.74 → 0.95 | 20.1 → 11.6 | 5.6 → 5.6 | 6/0/0 |
| idle 1 returning | 12 | 208.6 → 97.6 | 0.7 → 0.5 | 203.0 → 91.9 | 69.8 → 15.4 | 40.74 → 0.95 | 20.1 → 11.6 | 5.6 → 5.6 | 6/0/0 |
| idle 2 fresh | 12 | 346.1 → 162.2 | 0.6 → 0.6 | 170.2 → 78.3 | 133.1 → 29.8 | 79.45 → 1.27 | 36.3 → 23.0 | 5.6 → 5.5 | 6/0/0 |
| idle 2 returning | 12 | 340.4 → 162.1 | 0.4 → 0.5 | 167.4 → 78.3 | 133.1 → 29.8 | 79.46 → 1.27 | 36.3 → 23.0 | 5.6 → 5.5 | 6/0/0 |
| idle 4 fresh | 12 | 610.5 → 288.5 | 0.3 → 0.4 | 151.2 → 70.7 | 257.2 → 57.7 | 155.45 → 1.87 | 67.9 → 45.4 | 5.6 → 5.5 | 6/0/0 |
| idle 4 returning | 12 | 599.2 → 288.3 | 0.3 → 0.4 | 148.3 → 70.7 | 257.2 → 57.7 | 155.46 → 1.87 | 67.9 → 45.4 | 5.6 → 5.5 | 6/0/0 |
| native 1 fresh | 12 | 232.4 → 130.1 | 0.6 → 0.5 | 226.7 → 124.4 | 73.7 → 30.3 | 40.71 → 0.95 | 24.2 → 20.7 | 5.6 → 5.6 | 6/0/0 |
| native 1 returning | 12 | 229.6 → 129.8 | 0.6 → 0.6 | 223.9 → 124.2 | 73.8 → 30.3 | 40.72 → 0.95 | 24.2 → 20.7 | 5.6 → 5.6 | 6/0/0 |
| native 2 fresh | 12 | 384.9 → 220.3 | 0.2 → 0.5 | 189.6 → 107.2 | 141.0 → 55.6 | 79.39 → 1.27 | 44.3 → 37.4 | 5.6 → 5.6 | 6/0/0 |
| native 2 returning | 12 | 379.2 → 220.2 | 0.3 → 0.3 | 186.8 → 107.3 | 141.0 → 55.6 | 79.40 → 1.27 | 44.3 → 37.4 | 5.6 → 5.6 | 6/0/0 |
| native 4 fresh | 12 | 684.2 → 396.6 | 0.3 → 0.4 | 169.6 → 97.7 | 272.7 → 104.9 | 155.35 → 1.86 | 83.7 → 70.1 | 5.6 → 5.6 | 6/0/0 |
| native 4 returning | 12 | 673.1 → 396.5 | 0.5 → 0.3 | 166.8 → 97.7 | 272.9 → 104.9 | 155.39 → 1.86 | 83.8 → 70.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 1 fresh | 12 | 752.9 → 637.3 | 3.0 → 3.5 | 747.3 → 631.7 | 85.2 → 41.8 | 40.67 → 0.94 | 35.6 → 32.2 | 5.6 → 5.6 | 6/0/0 |
| chrome 1 returning | 12 | 718.1 → 605.5 | 7.2 → 8.5 | 712.4 → 600.0 | 85.2 → 41.8 | 40.68 → 0.94 | 35.7 → 32.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 2 fresh | 12 | 1,152.1 → 973.4 | 2.1 → 3.1 | 573.1 → 484.2 | 163.5 → 78.4 | 79.30 → 1.24 | 66.8 → 60.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 2 returning | 12 | 1,097.5 → 913.0 | 12.9 → 14.2 | 545.7 → 453.7 | 163.4 → 78.3 | 79.31 → 1.24 | 66.8 → 60.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 4 fresh | 12 | 1,932.4 → 1,608.8 | 2.1 → 7.6 | 478.1 → 394.5 | 317.0 → 149.9 | 155.14 → 1.82 | 128.1 → 115.0 | 5.6 → 5.6 | 6/0/0 |
| chrome 4 returning | 12 | 1,835.9 → 1,514.6 | 23.0 → 22.3 | 459.0 → 377.3 | 317.1 → 149.9 | 155.15 → 1.83 | 128.1 → 114.9 | 5.6 → 5.6 | 6/0/0 |

### Response and shutdown in milliseconds

Each time cell gives p50/p95. A cold result is a decoded frame for bare CLI, an empty window list at idle, or a verified screen change for a native or Chrome edit. Desktops in a pool start sequentially. Warm actions run concurrently, six per connected desktop. Explicit stop excludes disconnect, which is a separate pool time. The last column counts VMs by median cold latency.

| Work, count and profile | Starts per arm | Cold | Cold SD | Warm | Pool disconnect | Stop | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 3,284/7,591 → 784/4,341 | 1,229 → 1,195 | — | — | 244/258 → 143/200 | 6/0/0 |
| bare 1 returning | 12 | 2,863/3,119 → 658/821 | 132 → 91 | — | — | 245/256 → 143/151 | 6/0/0 |
| bare 2 fresh | 24 | 3,249/3,530 → 760/875 | 112 → 105 | — | — | 245/258 → 143/152 | 6/0/0 |
| bare 2 returning | 24 | 2,847/3,113 → 660/819 | 129 → 87 | — | — | 245/255 → 141/153 | 6/0/0 |
| bare 4 fresh | 48 | 3,243/3,537 → 709/873 | 124 → 104 | — | — | 246/258 → 141/154 | 6/0/0 |
| bare 4 returning | 48 | 2,854/3,118 → 655/814 | 125 → 90 | — | — | 245/257 → 142/155 | 6/0/0 |
| idle 1 fresh | 12 | 3,594/4,027 → 723/872 | 177 → 109 | 30/39 → 15/19 | 67.8/138.0 → 2.7/3.5 | 246/255 → 143/151 | 6/0/0 |
| idle 1 returning | 12 | 3,164/3,589 → 610/812 | 193 → 88 | 29/39 → 15/19 | 70.3/132.5 → 2.8/3.4 | 247/258 → 142/154 | 6/0/0 |
| idle 2 fresh | 24 | 3,577/3,976 → 724/864 | 166 → 101 | 37/53 → 20/30 | 128.3/245.0 → 5.3/6.0 | 245/256 → 142/152 | 6/0/0 |
| idle 2 returning | 24 | 3,163/3,562 → 612/805 | 186 → 86 | 38/52 → 20/30 | 128.0/248.3 → 5.1/6.2 | 245/256 → 142/152 | 6/0/0 |
| idle 4 fresh | 48 | 3,582/3,976 → 710/867 | 161 → 107 | 61/93 → 32/55 | 270.1/364.4 → 9.2/12.1 | 246/257 → 141/153 | 6/0/0 |
| idle 4 returning | 48 | 3,163/3,563 → 661/808 | 183 → 86 | 61/91 → 32/54 | 269.9/332.7 → 9.8/12.2 | 246/258 → 142/152 | 6/0/0 |
| native 1 fresh | 12 | 4,235/4,705 → 1,244/1,472 | 210 → 132 | 135/143 → 117/121 | 66.0/126.9 → 3.5/4.3 | 247/256 → 191/203 | 6/0/0 |
| native 1 returning | 12 | 3,825/4,278 → 1,113/1,375 | 230 → 118 | 135/144 → 116/121 | 70.1/117.6 → 3.6/4.1 | 248/257 → 192/203 | 6/0/0 |
| native 2 fresh | 24 | 4,225/4,678 → 1,224/1,419 | 213 → 128 | 142/158 → 122/132 | 128.0/236.0 → 8.1/11.3 | 246/255 → 170/210 | 6/0/0 |
| native 2 returning | 24 | 3,811/4,287 → 1,109/1,364 | 208 → 114 | 142/158 → 122/131 | 131.3/205.3 → 8.2/9.2 | 246/258 → 193/209 | 6/0/0 |
| native 4 fresh | 48 | 4,237/4,690 → 1,207/1,423 | 203 → 128 | 165/196 → 135/154 | 268.6/346.7 → 12.7/15.0 | 246/258 → 192/206 | 6/0/0 |
| native 4 returning | 48 | 3,836/4,285 → 1,115/1,368 | 209 → 113 | 165/194 → 135/154 | 267.0/357.1 → 12.0/15.7 | 246/260 → 193/205 | 6/0/0 |
| chrome 1 fresh | 12 | 5,840/14,435 → 1,908/8,443 | 2,504 → 2,667 | 135/143 → 117/121 | 72.8/123.5 → 6.0/9.6 | 460/674 → 298/367 | 6/0/0 |
| chrome 1 returning | 12 | 5,248/5,905 → 1,707/2,022 | 343 → 229 | 136/143 → 117/122 | 71.4/114.2 → 5.7/8.1 | 450/669 → 245/326 | 6/0/0 |
| chrome 2 fresh | 24 | 5,620/6,355 → 1,808/2,669 | 359 → 409 | 143/159 → 123/134 | 133.1/214.8 → 13.3/18.6 | 449/672 → 295/320 | 6/0/0 |
| chrome 2 returning | 24 | 5,221/5,908 → 1,703/2,040 | 332 → 236 | 143/159 → 123/133 | 135.9/218.6 → 12.8/18.4 | 448/674 → 248/323 | 6/0/0 |
| chrome 4 fresh | 48 | 5,701/6,363 → 2,056/2,714 | 348 → 387 | 170/207 → 137/163 | 289.0/397.2 → 30.8/43.4 | 448/668 → 300/376 | 6/0/0 |
| chrome 4 returning | 48 | 5,252/5,897 → 1,692/2,043 | 317 → 231 | 170/203 → 136/159 | 289.6/369.5 → 33.2/39.0 | 451/469 → 248/317 | 6/0/0 |

### Text and first screenshot

Each desktop makes one explicit view(0) call after its warm actions. It is the first screenshot for the connected worker. Native and Chrome traces first query the window list and the accessibility tree. Timings are p50/p95 in ms. The last three columns show the median component and whole-pool PSS after the trace in MiB. The idle worker can defer loading image libraries until this call.

| Work, count and profile | Calls each per arm | Windows | Tree | View | Fronts | Workers | Whole |
|---|---:|---:|---:|---:|---:|---:|---:|
| idle 1 fresh | 12 | — | — | 66.2/91.9 → 54.9/68.2 | 40.78 → 1.02 | 31.0 → 19.6 | 222.3 → 105.7 |
| idle 1 returning | 12 | — | — | 62.3/87.2 → 51.6/65.0 | 40.78 → 1.02 | 31.0 → 19.6 | 219.5 → 105.7 |
| idle 2 fresh | 24 | — | — | 63.4/87.0 → 49.3/64.8 | 79.53 → 1.39 | 57.8 → 38.1 | 367.7 → 177.7 |
| idle 2 returning | 24 | — | — | 64.5/87.2 → 51.4/65.8 | 79.54 → 1.39 | 57.8 → 38.1 | 362.0 → 177.6 |
| idle 4 fresh | 48 | — | — | 63.6/87.1 → 51.3/65.8 | 155.67 → 2.12 | 110.7 → 74.4 | 653.5 → 318.3 |
| idle 4 returning | 48 | — | — | 64.0/87.0 → 50.7/65.2 | 155.69 → 2.12 | 110.6 → 74.4 | 642.1 → 318.1 |
| native 1 fresh | 12 | 31.0/38.3 → 15.9/19.4 | 83.0/106.3 → 48.9/64.2 | 60.3/83.0 → 40.2/50.4 | 40.80 → 1.04 | 30.9 → 26.1 | 239.3 → 135.6 |
| native 1 returning | 12 | 32.0/39.3 → 15.2/19.7 | 82.8/106.8 → 48.5/65.6 | 60.4/83.2 → 38.6/51.1 | 40.80 → 1.04 | 30.9 → 26.2 | 236.5 → 135.4 |
| native 2 fresh | 24 | 30.7/39.9 → 14.7/20.2 | 80.3/105.4 → 47.6/64.4 | 63.2/83.7 → 40.6/51.7 | 79.59 → 1.45 | 57.6 → 48.1 | 398.5 → 231.2 |
| native 2 returning | 24 | 30.4/38.7 → 15.1/20.4 | 79.3/104.6 → 48.1/65.7 | 62.0/85.6 → 41.0/53.2 | 79.58 → 1.45 | 57.6 → 48.1 | 392.9 → 231.1 |
| native 4 fresh | 48 | 30.9/40.9 → 15.5/20.1 | 82.7/111.2 → 49.0/65.2 | 61.4/84.5 → 40.7/52.4 | 155.79 → 2.22 | 110.3 → 91.1 | 711.4 → 418.1 |
| native 4 returning | 48 | 30.8/39.3 → 15.6/20.2 | 81.3/106.7 → 48.6/65.5 | 63.6/83.8 → 40.2/52.6 | 155.80 → 2.22 | 110.3 → 91.1 | 700.3 → 417.9 |
| chrome 1 fresh | 12 | 33.2/41.5 → 16.6/39.6 | 106.7/146.5 → 79.4/116.6 | 62.8/85.6 → 41.3/53.6 | 40.90 → 1.07 | 42.4 → 37.7 | 760.8 → 643.8 |
| chrome 1 returning | 12 | 32.7/41.1 → 15.9/21.9 | 107.5/150.7 → 80.6/114.0 | 63.3/84.8 → 40.7/53.4 | 40.92 → 1.07 | 42.4 → 37.6 | 726.3 → 611.9 |
| chrome 2 fresh | 24 | 32.8/42.2 → 15.9/21.6 | 106.3/148.3 → 80.4/111.1 | 65.2/85.3 → 43.7/55.0 | 79.78 → 1.49 | 80.2 → 70.9 | 1,167.8 → 973.7 |
| chrome 2 returning | 24 | 32.5/42.5 → 16.5/22.5 | 108.0/148.9 → 81.5/115.4 | 64.8/86.3 → 42.7/55.8 | 79.79 → 1.49 | 80.0 → 70.8 | 1,113.5 → 924.7 |
| chrome 4 fresh | 48 | 32.8/43.4 → 16.5/21.7 | 107.4/155.1 → 79.6/114.7 | 66.3/88.4 → 42.3/55.1 | 156.12 → 2.32 | 156.4 → 136.1 | 1,951.1 → 1,619.8 |
| chrome 4 returning | 48 | 32.8/42.1 → 16.3/21.8 | 109.0/150.2 → 83.3/130.0 | 64.5/85.8 → 44.0/55.7 | 156.16 → 2.33 | 155.5 → 136.1 | 1,866.5 → 1,537.9 |

### Installed browser and display costs

One simple Chrome page per desktop in the base comparison. Process counts, component PSS in MiB and host counters are pool medians. The host columns measure the whole VM and can include other activity. The host swap change is independent of process SwapPss.

| Work, count and profile | Chrome | Playwright | Display | Processes | Chrome processes | Host PSI some µs | Available MiB | Swap Δ MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| chrome 1 fresh | 403.8 → 405.0 | 122.7 → 109.5 | 121.4 → 68.6 | 39.0 → 38.0 | 16.0 → 16.0 | 0 → 0 | 14,481 → 14,560 | 0 → 0 |
| chrome 1 returning | 372.5 → 373.7 | 122.7 → 109.3 | 118.6 → 68.6 | 35.0 → 34.0 | 12.0 → 12.0 | 0 → 0 | 14,530 → 14,608 | 0 → 0 |
| chrome 2 fresh | 578.8 → 591.9 | 195.7 → 168.8 | 185.7 → 117.1 | 75.0 → 74.0 | 31.0 → 32.0 | 0.5 → 0.5 | 14,054 → 14,188 | 0 → 0 |
| chrome 2 returning | 529.7 → 531.5 | 196.0 → 168.7 | 180.1 → 116.9 | 68.0 → 66.0 | 24.0 → 24.0 | 1 → 1 | 14,138 → 14,277 | 0 → 0 |
| chrome 4 fresh | 912.5 → 930.5 | 342.4 → 287.1 | 313.4 → 212.6 | 147.0 → 144.0 | 61.0 → 62.0 | 0 → 0 | 13,218 → 13,496 | 0 → 0 |
| chrome 4 returning | 828.2 → 838.4 | 342.5 → 287.7 | 302.1 → 212.6 | 134.0 → 130.0 | 48.0 → 48.0 | 0 → 0 | 13,355 → 13,642 | 0 → 0 |

### First Chrome use on each comparison VM

The base comparison opens one fresh Chrome desktop after the nonbrowser cases. Each VM has four such fresh starts, one per arm cycle. Only the first uses Chrome before the other arm has launched it. The table keeps its measured latency, user-slice I/O pressure time and major page faults. The last two columns show medians for the remaining fresh starts of each arm on that VM. They illustrate the order effect and have unequal counts. Every first use remains in the comparison above. I/O stalls can overlap other work and cannot be subtracted as a correction.

| VM run | First | Cold ms | Activation ms | I/O some ms | Major faults | Later A ms | Later B ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 49062534712 | A | 6,157 | 3,053 | 407 | 2,890 | 5,858 | 1,972 |
| 49062536712 | B | 8,443 | 648 | 4,931 | 2,916 | 6,302 | 2,211 |
| 49062538678 | A | 14,435 | 2,892 | 7,565 | 2,883 | 5,487 | 1,546 |
| 49062563888 | B | 7,221 | 471 | 4,553 | 2,927 | 5,491 | 1,529 |
| 49062565740 | A | 5,712 | 2,933 | 360 | 2,884 | 5,563 | 1,712 |
| 49062567872 | B | 7,204 | 632 | 4,034 | 2,928 | 5,851 | 1,832 |

### CPU seconds, peaks and disk

Each value is the pool median. Idle covers eight seconds after a six-second settle. Trace includes the six warm calls, text checks and a screenshot. Whole lifecycle includes start, verification, idle, queue or handoff when applicable, and cleanup. The user slice includes the manager, shared services, browser children and short-lived helpers. Direct CPU is an attribution estimate from observed process and waited-child counters. See the [accounting rules](verification.md#reproduce-the-resource-comparison). Peak is growth of the user-slice high-water mark in MiB. Disk is the net allocation change after stop in MiB.

| Work, count and profile | Start | Idle | Direct idle | Trace | Direct trace | Lifecycle | Peak growth | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 1.50 → 0.87 | 0.004 → 0.004 | 0.001 → 0 | — | — | 1.78 → 1.06 | 93.3 → 70.2 | 0.1 → 0.1 |
| bare 1 returning | 1.04 → 0.79 | 0.004 → 0.003 | 0.001 → 0 | — | — | 1.31 → 1.00 | 92.8 → 69.0 | 0.01 → 0.01 |
| bare 2 fresh | 2.85 → 1.75 | 0.006 → 0.004 | 0.002 → 0 | — | — | 3.36 → 2.14 | 176.4 → 125.0 | 0.3 → 0.3 |
| bare 2 returning | 2.05 → 1.59 | 0.006 → 0.004 | 0.001 → 0 | — | — | 2.56 → 1.98 | 169.9 → 124.2 | 0.02 → 0.02 |
| bare 4 fresh | 5.62 → 3.33 | 0.010 → 0.006 | 0.003 → 0 | — | — | 6.66 → 4.13 | 346.8 → 235.9 | 0.6 → 0.6 |
| bare 4 returning | 4.21 → 3.07 | 0.009 → 0.005 | 0.003 → 0 | — | — | 5.23 → 3.81 | 329.6 → 234.9 | 0.05 → 0.05 |
| idle 1 fresh | 1.78 → 0.86 | 0.004 → 0.004 | 0.001 → 0 | 0.250 → 0.144 | 0.216 → 0.122 | 2.39 → 1.22 | 147.6 → 77.0 | 0.1 → 0.1 |
| idle 1 returning | 1.36 → 0.79 | 0.004 → 0.003 | 0.001 → 0 | 0.247 → 0.143 | 0.208 → 0.125 | 1.96 → 1.15 | 143.9 → 76.4 | 0 → 0 |
| idle 2 fresh | 3.57 → 1.69 | 0.006 → 0.004 | 0.002 → 0 | 0.480 → 0.276 | 0.417 → 0.229 | 4.70 → 2.36 | 296.9 → 150.7 | 0.3 → 0.2 |
| idle 2 returning | 2.70 → 1.58 | 0.006 → 0.004 | 0.001 → 0 | 0.493 → 0.287 | 0.413 → 0.249 | 3.83 → 2.27 | 295.8 → 155.1 | 0 → 0 |
| idle 4 fresh | 7.09 → 3.27 | 0.009 → 0.006 | 0.003 → 0 | 0.993 → 0.536 | 0.846 → 0.471 | 9.38 → 4.55 | 591.0 → 298.2 | 0.5 → 0.5 |
| idle 4 returning | 5.53 → 3.12 | 0.009 → 0.006 | 0.003 → 0 | 0.983 → 0.546 | 0.842 → 0.481 | 7.88 → 4.42 | 583.9 → 304.6 | 0 → 0 |
| native 1 fresh | 2.05 → 1.18 | 0.011 → 0.009 | 0.001 → 0 | 0.419 → 0.228 | 0.343 → 0.180 | 3.31 → 2.11 | 190.3 → 126.6 | 0.1 → 0.1 |
| native 1 returning | 1.64 → 1.08 | 0.011 → 0.009 | 0.001 → 0 | 0.422 → 0.223 | 0.337 → 0.177 | 2.94 → 2.02 | 187.1 → 126.2 | 0.004 → 0.004 |
| native 2 fresh | 4.07 → 2.32 | 0.014 → 0.015 | 0.002 → 0 | 0.817 → 0.456 | 0.668 → 0.332 | 7.39 → 4.44 | 330.0 → 203.0 | 0.3 → 0.2 |
| native 2 returning | 3.29 → 2.11 | 0.014 → 0.015 | 0.002 → 0 | 0.807 → 0.462 | 0.652 → 0.333 | 6.55 → 4.23 | 324.2 → 202.2 | 0 → 0 |
| native 4 fresh | 8.33 → 4.41 | 0.017 → 0.020 | 0.004 → 0 | 1.641 → 0.885 | 1.333 → 0.670 | 11.43 → 6.33 | 652.4 → 400.9 | 0.5 → 0.5 |
| native 4 returning | 6.79 → 4.29 | 0.017 → 0.021 | 0.004 → 0 | 1.643 → 0.883 | 1.346 → 0.683 | 9.95 → 6.22 | 640.5 → 401.1 | 0 → 0 |
| chrome 1 fresh | 3.48 → 2.74 | 0.036 → 0.034 | 0.001 → 0 | 0.528 → 0.307 | 0.382 → 0.196 | 5.56 → 4.44 | 449.7 → 374.8 | 7.2 → 7.2 |
| chrome 1 returning | 2.94 → 2.62 | 0.034 → 0.031 | 0.001 → 0 | 0.525 → 0.316 | 0.382 → 0.201 | 4.13 → 3.48 | 409.3 → 337.3 | 0.1 → 0.1 |
| chrome 2 fresh | 7.44 → 5.89 | 0.080 → 0.065 | 0.002 → 0 | 1.015 → 0.624 | 0.755 → 0.390 | 10.39 → 8.69 | 886.7 → 737.0 | 14.4 → 14.4 |
| chrome 2 returning | 5.87 → 5.11 | 0.058 → 0.060 | 0.002 → 0 | 1.016 → 0.594 | 0.739 → 0.393 | 8.11 → 6.78 | 801.1 → 656.9 | 0.2 → 0.2 |
| chrome 4 fresh | 16.62 → 13.46 | 0.195 → 0.151 | 0.004 → 0 | 2.075 → 1.253 | 1.503 → 0.788 | 22.15 → 17.64 | 1,742.9 → 1,458.4 | 28.8 → 28.8 |
| chrome 4 returning | 12.20 → 10.27 | 0.137 → 0.107 | 0.004 → 0 | 2.101 → 1.254 | 1.517 → 0.813 | 16.62 → 13.41 | 1,584.5 → 1,300.9 | 0.4 → 0.4 |

### Queued admission and human takeover

Queue tests add a third request with two occupied slots. Time includes deliberately retiring one client. The other desktop must retain its verified content. Handoff tests on one native desktop measure the listener, the parked session and the first confirmed response after explicit release. The external viewer is tested separately. Time cells give p50/p95 in ms.

| Profile | Trials each per arm | Queue | Free to ready | Handoff | Release | Parked MiB | Parked CPU s / 8 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| fresh | 12 | 8,230/8,507 → 848/1,043 | 7,840/8,076 → 600/734 | 312/367 → 300/379 | 91/112 → 72/92 | 266.7 → 163.2 | 0.010 → 0.009 |
| returning | 12 | 8,232/8,504 → 855/1,056 | 7,838/8,080 → 603/743 | 311/366 → 300/355 | 95/111 → 77/85 | 263.8 → 163.0 | 0.010 → 0.010 |

### Three-tab Chrome with Playwright

The local catalog requires a receipt, CSV, iframe interaction, saved edits and a rendered canvas. Cold time covers a verified initial download and three usable tabs. Each web trace performs four orders per desktop. Pressure traces use two desktops and 16 orders each. Endurance uses two desktops and 97 orders each over at least 32 minutes. Settled and active are whole PSS before and after the trace. Retained follows 30 seconds of quiet. All memory columns are in MiB.

**budget** has no complete matched VM. See the failed attempts above.

**reclaim** has no complete matched VM. See the failed attempts above.

| Case | Pools per arm | Settled | Active | Active SD | Retained | Active + SwapPss | Slice peak | Active lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 10 | 844.0 → 720.8 | 897.5 → 770.2 | 0.9 → 10.0 | 838.0 → 709.8 | 897.5 → 770.2 | 1,759.4 → 1,671.6 | 5/0/0 |
| 1 returning | 10 | 814.5 → 695.8 | 869.6 → 746.2 | 2.0 → 2.6 | 814.7 → 692.1 | 869.6 → 746.2 | 1,745.5 → 1,658.7 | 5/0/0 |
| 2 fresh | 10 | 1,323.1 → 1,135.9 | 1,413.9 → 1,198.6 | 2.9 → 6.5 | 1,301.9 → 1,097.6 | 1,413.9 → 1,198.6 | 2,332.8 → 2,157.1 | 5/0/0 |
| 2 returning | 10 | 1,279.2 → 1,085.3 | 1,372.6 → 1,164.1 | 4.4 → 5.6 | 1,252.4 → 1,059.2 | 1,372.6 → 1,164.1 | 2,287.4 → 2,111.9 | 5/0/0 |
| 4 fresh | 10 | 2,257.7 → 1,926.4 | 2,408.3 → 2,056.2 | 15.5 → 17.4 | 2,245.8 → 1,865.4 | 2,408.3 → 2,056.2 | 3,413.5 → 3,098.1 | 5/0/0 |
| 4 returning | 10 | 2,176.2 → 1,853.0 | 2,336.6 → 2,011.8 | 17.3 → 12.1 | 2,154.1 → 1,791.5 | 2,336.6 → 2,011.8 | 3,328.2 → 3,026.6 | 5/0/0 |
| endurance | 2 | 1,325.1 → 1,132.0 | 1,368.6 → 1,177.5 | 6.3 → 1.9 | 1,344.5 → 1,149.8 | 1,368.6 → 1,177.5 | 2,138.5 → 1,974.4 | 2/0/0 |
| pressure | 6 | 813.4 → 738.0 | 982.9 → 817.4 | 32.7 → 54.6 | 850.8 → 750.5 | 1,433.9 → 1,138.4 | 2,114.5 → 1,937.5 | 3/0/0 |

Active components and process counts are pool medians. The display column includes TigerVNC and the main XFCE processes. A fractional count is a median of integer counts. Disk is net allocation after shutdown in MiB.

| Case | OwnDesk | Display | Chrome | Node driver | Processes | Chrome processes | Renderers | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 95.5 → 47.5 | 121.4 → 68.4 | 529.7 → 532.3 | 131.5 → 109.5 | 42.0 → 41.0 | 19.0 → 19.0 | 9.0 → 9.0 | 7.3 → 7.3 |
| 1 returning | 95.5 → 47.4 | 118.5 → 68.5 | 505.5 → 507.8 | 130.6 → 109.7 | 38.0 → 37.0 | 15.0 → 15.0 | 5.0 → 5.0 | 0.1 → 0.1 |
| 2 fresh | 184.1 → 89.5 | 185.8 → 116.8 | 805.1 → 804.9 | 210.6 → 169.6 | 81.0 → 79.0 | 37.0 → 37.0 | 17.0 → 17.0 | 14.5 → 14.5 |
| 2 returning | 184.2 → 89.2 | 180.1 → 116.9 | 769.7 → 771.5 | 210.6 → 169.2 | 74.0 → 72.0 | 30.0 → 30.0 | 10.0 → 10.0 | 0.3 → 0.3 |
| 4 fresh | 358.0 → 175.2 | 313.3 → 212.7 | 1,318.5 → 1,353.9 | 370.3 → 288.9 | 158.0 → 154.0 | 72.0 → 72.0 | 32.0 → 32.0 | 29.1 → 29.0 |
| 4 returning | 358.1 → 171.5 | 302.5 → 212.6 | 1,260.6 → 1,310.9 | 369.7 → 288.4 | 146.0 → 142.0 | 60.0 → 60.0 | 20.0 → 20.0 | 0.6 → 0.6 |
| endurance | 187.0 → 89.4 | 187.7 → 116.9 | 777.0 → 783.3 | 188.9 → 171.1 | 84.0 → 82.0 | 40.0 → 40.0 | 16.0 → 16.0 | 60.7 → 60.7 |
| pressure | 146.7 → 63.6 | 83.8 → 41.8 | 616.7 → 608.8 | 128.0 → 93.3 | 80.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 14.6 → 14.6 |

Times are p50/p95 in milliseconds and CPU is median seconds. Individual order timings include the requested operations on one desktop. The controller separately checks saved state and the final rendering. Lifetime CPU includes initialization and shutdown. The endurance interval includes the scheduled gaps.

| Case | Cold | Orders per arm | Order | Order SD | Trace CPU | Direct trace CPU | Lifetime CPU | Stop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 6,139/13,710 → 2,319/13,229 | 40 | 344/464 → 329/474 | 51 → 74 | 1.67 → 1.56 | 0.26 → 0.17 | 8.05 → 6.81 | 527/742 → 358/492 |
| 1 returning | 5,572/6,296 → 1,997/2,514 | 40 | 352/461 → 328/408 | 44 → 42 | 1.73 → 1.56 | 0.26 → 0.17 | 6.85 → 5.84 | 506/739 → 322/412 |
| 2 fresh | 6,028/6,756 → 2,327/3,124 | 80 | 465/626 → 449/550 | 72 → 59 | 3.49 → 3.30 | 0.51 → 0.35 | 16.02 → 13.91 | 504/713 → 354/392 |
| 2 returning | 5,602/6,461 → 2,101/2,545 | 80 | 466/561 → 457/570 | 56 → 57 | 3.55 → 3.37 | 0.52 → 0.36 | 13.55 → 12.14 | 508/734 → 301/450 |
| 4 fresh | 5,998/6,735 → 2,583/3,193 | 160 | 832/1,033 → 791/1,019 | 114 → 121 | 7.60 → 7.03 | 1.04 → 0.71 | 32.69 → 28.69 | 502/739 → 352/786 |
| 4 returning | 5,717/6,318 → 2,114/2,561 | 160 | 821/1,028 → 780/960 | 118 → 109 | 7.44 → 6.88 | 1.04 → 0.70 | 28.20 → 24.24 | 494/731 → 298/429 |
| endurance | 5,764/7,206 → 1,996/2,691 | 388 | 408/453 → 398/442 | 25 → 27 | 74.50 → 72.30 | 7.68 → 4.40 | 85.88 → 81.71 | 703/709 → 347/352 |
| pressure | 6,002/16,531 → 2,044/10,285 | 192 | 410/628 → 383/659 | 71 → 81 | 11.20 → 10.09 | 1.13 → 0.72 | 23.60 → 20.58 | 488/494 → 340/395 |

### Memory pressure

MemoryHigh is a reclaim threshold. The 840 MiB case permits swap. The 1,000 MiB case includes the supervisors in the desktop slice. The 920 MiB case excludes them from that slice. Both latter cases set the slice swap limit to zero. Whole PSS still includes those processes. Pressure applies after launch. The table reports medians of the per-trace deltas, sampled swap maximum and available host memory at settle. PSI is pressure stall time. Some and full periods overlap.

| Case and MiB | Swap MiB | High events | Some s | Full s | Major faults | Host some s | Available MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| pressure 840 | 457.6 → 350.8 | 979 → 442 | 0.539 → 0.332 | 0.513 → 0.308 | 51,076 → 40,893 | 0.500 → 0.336 | 13,842 → 13,880 |

### Simultaneous first input

The event count includes every recorded row, even from a failed or partial VM. Timings are p50/p95 for correct inputs on complete series only. The CPU figure is the median for a simultaneous group. Each group must produce one trusted insertion in the intended foreground tab per desktop, with the prior editor untouched. A failed setup can leave planned rows missing.

| Plan | Desktops and profile | A correct | B correct | Timed A / B | A ms | B ms | Series CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| first | 1 alone fresh | 8/8 | 8/8 | 8 / 8 | 5,806/17,908 | 2,059/13,290 | 3.67 → 3.06 |
| first | 1 alone returning | 8/8 | 8/8 | 8 / 8 | 5,280/5,526 | 1,799/1,961 | 2.88 → 2.74 |
| first | 1 editor fresh | 8/8 | 8/8 | 8 / 8 | 5,989/6,495 | 2,275/2,549 | 3.87 → 3.35 |
| first | 1 editor returning | 8/8 | 8/8 | 8 / 8 | 5,766/6,009 | 2,075/2,360 | 3.24 → 3.04 |
| first | 2 alone fresh | 16/16 | 16/16 | 16 / 16 | 6,158/6,723 | 3,331/3,932 | 7.23 → 6.44 |
| first | 2 alone returning | 16/16 | 16/16 | 16 / 16 | 5,650/6,172 | 2,978/3,380 | 6.01 → 5.70 |
| first | 2 editor fresh | 16/16 | 16/16 | 16 / 16 | 6,770/7,441 | 3,572/4,216 | 7.96 → 6.89 |
| first | 2 editor returning | 16/16 | 16/16 | 16 / 16 | 6,209/6,918 | 3,280/3,838 | 6.73 → 6.20 |
| first | 4 alone fresh | 32/32 | 32/32 | 32 / 32 | 9,371/10,995 | 6,768/8,273 | 15.73 → 13.88 |
| first | 4 alone returning | 32/32 | 32/32 | 32 / 32 | 8,156/9,613 | 6,119/7,313 | 13.08 → 12.29 |
| first | 4 editor fresh | 32/32 | 32/32 | 32 / 32 | 10,194/12,007 | 7,225/9,168 | 17.07 → 14.62 |
| first | 4 editor returning | 32/32 | 32/32 | 32 / 32 | 9,048/10,239 | 6,705/8,145 | 14.81 → 13.42 |
| first-pressure | 1 alone fresh | 8/8 | 8/8 | 4 / 4 | 6,900/10,587 | 2,860/3,190 | 3.74 → 3.13 |
| first-pressure | 1 alone returning | 5/5 | 8/8 | 4 / 4 | 5,853/6,060 | 2,613/2,938 | 3.19 → 2.80 |
| first-pressure | 1 editor fresh | 4/4 | 8/8 | 4 / 4 | 6,486/6,852 | 2,892/3,109 | 4.14 → 3.48 |
| first-pressure | 1 editor returning | 4/4 | 8/8 | 4 / 4 | 5,962/6,386 | 2,552/3,154 | 3.35 → 3.00 |
| first-pressure | 2 alone fresh | 10/10 | 16/16 | 8 / 8 | 6,918/7,493 | 3,695/4,123 | 7.56 → 6.42 |
| first-pressure | 2 alone returning | 10/10 | 16/16 | 8 / 8 | 6,483/7,041 | 3,311/3,421 | 6.26 → 5.73 |
| first-pressure | 2 editor fresh | 7/8 | 16/16 | 7 / 8 | 7,146/7,797 | 3,813/4,172 | 8.34 → 6.80 |
| first-pressure | 2 editor returning | 8/8 | 16/16 | 8 / 8 | 6,801/6,950 | 3,573/3,744 | 6.76 → 6.23 |
| first-pressure | 4 alone fresh | 16/20 | 32/32 | 12 / 16 | 12,010/13,016 | 7,252/9,171 | 20.78 → 14.12 |
| first-pressure | 4 alone returning | 14/16 | 32/32 | 14 / 16 | 8,883/9,873 | 6,092/6,692 | 13.47 → 12.49 |
| first-pressure | 4 editor fresh | 15/16 | 32/32 | 15 / 16 | 10,872/13,858 | 7,108/8,118 | 18.97 → 14.54 |
| first-pressure | 4 editor returning | 14/16 | 32/32 | 14 / 16 | 9,364/10,128 | 6,252/7,057 | 15.96 → 12.83 |

### Separate four-desktop diagnostics

Two full minutes after sending the same key to all four displays together. Each arm must return four correct acknowledgments. CPU is in seconds. Final PSS is in MiB. Timer indicates whether the reaper fired during minute two. The diagnostic includes extra instrumentation. No timing samples from this job enter the main comparison.

| Run | Build | Workload | First min | Second min | Total | Direct min 2 | App min 2 | Timer | End PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49062822246 | 7235f46 | native | 0.092 | 0.057 | 0.148 | 0.030 | 0 | 0 | 671.1 |
| 49062822246 | 7235f46 | chrome | 0.938 | 0.838 | 1.776 | 0.028 | 0.611 | 0 | 1,833.4 |
| 49062822246 | b1ab44b | native | 0.178 | 0.034 | 0.212 | 0 | 0 | 0 | 397.5 |
| 49062822246 | b1ab44b | chrome | 2.155 | 1.680 | 3.835 | 0 | 1.359 | 1 | 1,532.3 |
| 49062824238 | b1ab44b | native | 0.085 | 0.032 | 0.117 | 0 | 0 | 0 | 396.8 |
| 49062824238 | b1ab44b | chrome | 3.867 | 1.130 | 4.997 | 0 | 0.755 | 1 | 1,523.0 |
| 49062824238 | 7235f46 | native | 0.114 | 0.224 | 0.338 | 0.031 | 0 | 1 | 671.1 |
| 49062824238 | 7235f46 | chrome | 1.192 | 0.907 | 2.099 | 0.030 | 0.740 | 0 | 1,812.6 |

Five low-entropy and five high-entropy screenshots on each returning connection after native and browser use. The earlier rc.1 report used a fresh default connection. Medians of wall time and retained PSS change relative to the start of each class are shown for each class. The last columns cover total allocated MiB in the separate four-profile disk probe after the first and fourth stops.

| Run | Build | Flat ms | Front Δ MiB | Worker Δ MiB | Detailed ms | Front Δ MiB | Worker Δ MiB | Disk 1 | Disk 4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49062822246 | 7235f46 | 96.47 | 0.02 | -0.05 | 218.05 | 39.83 | 4.04 | 28.76 | 29.62 |
| 49062822246 | b1ab44b | 26.60 | 0.05 | -0.05 | 173.14 | 0.13 | 0 | 28.75 | 29.23 |
| 49062824238 | b1ab44b | 36.76 | 0.05 | -0.05 | 325.78 | 0.13 | -0.05 | 28.77 | 29.25 |
| 49062824238 | 7235f46 | 72.78 | 0.02 | -0.05 | 301.17 | 39.82 | 4.04 | 28.76 | 29.19 |

## Previous optimized release

A is `3850c0fb7bb1e76729d669172952ab87383b0400`. B is `b1ab44bf2ba7a0723cea3ba22642bb6720d38d54`.

The recorded outcomes include failures and partial VMs. Rows are pool samples in compare, trace sessions for the web plans, complete diagnostic arms in profile and individual attempted inputs in first. The matched column counts complete series used for timing, including complete first-input series with missed actions. Missing counts planned rows absent from the log. A rejected measurement or teardown failure can fail CI even with no negative grade in the recorded rows.

| Suite | VMs | CI passed | Matched | A successful / recorded | B successful / recorded | Missing |
|---|---:|---:|---:|---:|---:|---:|
| compare | 6 | 5 | 5 | 240/241 | 240/240 | 95 |
| profile | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| web | 6 | 6 | 6 | 72/72 | 72/72 | 0 |
| pressure | 4 | 2 | 2 | 4/6 | 5/5 | 5 |
| reclaim | 4 | 4 | 4 | 8/8 | 8/8 | 0 |
| budget | 4 | 4 | 4 | 8/8 | 8/8 | 0 |
| endurance | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| first | 4 | 4 | 4 | 224/224 | 224/224 | 0 |
| first-pressure | 4 | 2 | 3 | 219/220 | 224/224 | 4 |

### Settled PSS in MiB

Each row gives the whole pool, the sample SD of that total, the typical single desktop excluding shared services, direct OwnDesk processes across the pool, and components. The last column counts VMs where the candidate's median whole PSS was lower, equal or higher. Each VM contributes two samples per arm per row. The CLI-only workload has no MCP processes.

| Work, count and profile | Pools per arm | Whole | SD | One desktop | OwnDesk | Fronts | Workers | Shared | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 10 | 91.1 → 85.0 | 0.5 → 0.6 | 85.4 → 79.4 | 8.9 → 2.9 | 0 → 0 | 0 → 0 | 5.7 → 5.6 | 5/0/0 |
| bare 1 returning | 10 | 91.0 → 85.1 | 0.3 → 0.6 | 85.3 → 79.4 | 8.9 → 2.9 | 0 → 0 | 0 → 0 | 5.7 → 5.6 | 5/0/0 |
| bare 2 fresh | 10 | 150.1 → 138.1 | 0.3 → 0.4 | 72.2 → 66.2 | 17.5 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 5/0/0 |
| bare 2 returning | 10 | 150.0 → 138.0 | 0.4 → 0.4 | 72.2 → 66.2 | 17.5 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 5/0/0 |
| bare 4 fresh | 10 | 265.2 → 241.6 | 0.4 → 0.3 | 64.8 → 58.9 | 34.1 → 10.4 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 5/0/0 |
| bare 4 returning | 10 | 265.1 → 241.6 | 0.2 → 0.4 | 64.8 → 58.9 | 34.1 → 10.4 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 5/0/0 |
| idle 1 fresh | 10 | 152.0 → 97.6 | 0.5 → 0.6 | 146.3 → 92.0 | 69.7 → 15.4 | 40.83 → 0.95 | 20.1 → 11.6 | 5.7 → 5.6 | 5/0/0 |
| idle 1 returning | 10 | 151.7 → 97.4 | 0.5 → 0.4 | 146.0 → 91.8 | 69.7 → 15.4 | 40.81 → 0.95 | 20.1 → 11.6 | 5.7 → 5.6 | 5/0/0 |
| idle 2 fresh | 10 | 265.3 → 162.1 | 0.3 → 0.5 | 129.8 → 78.3 | 132.9 → 29.7 | 79.58 → 1.27 | 36.2 → 23.0 | 5.6 → 5.6 | 5/0/0 |
| idle 2 returning | 10 | 265.1 → 162.2 | 0.4 → 0.5 | 129.7 → 78.4 | 132.9 → 29.7 | 79.60 → 1.27 | 36.2 → 23.0 | 5.6 → 5.6 | 5/0/0 |
| idle 4 fresh | 10 | 487.6 → 288.5 | 0.3 → 0.2 | 120.4 → 70.7 | 256.8 → 57.7 | 155.68 → 1.87 | 67.8 → 45.4 | 5.6 → 5.5 | 5/0/0 |
| idle 4 returning | 10 | 487.5 → 288.3 | 0.5 → 0.3 | 120.4 → 70.7 | 256.8 → 57.7 | 155.71 → 1.87 | 67.8 → 45.4 | 5.6 → 5.5 | 5/0/0 |
| native 1 fresh | 10 | 169.0 → 129.9 | 0.4 → 0.5 | 163.3 → 124.2 | 69.5 → 30.3 | 40.76 → 0.95 | 20.0 → 20.7 | 5.7 → 5.7 | 5/0/0 |
| native 1 returning | 10 | 169.0 → 129.8 | 0.4 → 0.4 | 163.4 → 124.2 | 69.5 → 30.2 | 40.77 → 0.95 | 20.0 → 20.6 | 5.7 → 5.7 | 5/0/0 |
| native 2 fresh | 10 | 297.2 → 220.2 | 0.5 → 0.6 | 145.8 → 107.3 | 132.6 → 55.5 | 79.47 → 1.27 | 36.1 → 37.4 | 5.6 → 5.6 | 5/0/0 |
| native 2 returning | 10 | 297.0 → 220.1 | 0.4 → 0.3 | 145.7 → 107.3 | 132.7 → 55.5 | 79.51 → 1.27 | 36.2 → 37.4 | 5.6 → 5.6 | 5/0/0 |
| native 4 fresh | 10 | 547.8 → 396.6 | 0.5 → 0.3 | 135.6 → 97.7 | 256.5 → 104.9 | 155.55 → 1.87 | 67.8 → 70.1 | 5.6 → 5.6 | 5/0/0 |
| native 4 returning | 10 | 547.8 → 396.7 | 0.3 → 0.4 | 135.5 → 97.7 | 256.5 → 104.9 | 155.56 → 1.86 | 67.8 → 70.1 | 5.6 → 5.6 | 5/0/0 |
| chrome 1 fresh | 10 | 677.5 → 636.0 | 7.9 → 6.5 | 671.8 → 630.3 | 81.4 → 41.8 | 40.74 → 0.94 | 31.9 → 32.2 | 5.6 → 5.6 | 5/0/0 |
| chrome 1 returning | 10 | 646.3 → 605.8 | 8.6 → 6.2 | 640.7 → 600.3 | 81.4 → 41.8 | 40.74 → 0.94 | 31.9 → 32.1 | 5.6 → 5.6 | 5/0/0 |
| chrome 2 fresh | 10 | 1,037.7 → 975.5 | 8.4 → 5.0 | 520.3 → 484.4 | 155.8 → 78.3 | 79.39 → 1.24 | 59.4 → 60.0 | 5.6 → 5.6 | 5/0/0 |
| chrome 2 returning | 10 | 992.1 → 914.1 | 6.9 → 16.2 | 494.0 → 454.4 | 155.9 → 78.3 | 79.41 → 1.24 | 59.4 → 60.0 | 5.6 → 5.6 | 5/0/0 |
| chrome 4 fresh | 10 | 1,747.0 → 1,608.5 | 7.8 → 7.0 | 432.2 → 400.7 | 302.1 → 149.9 | 155.32 → 1.83 | 113.5 → 114.9 | 5.6 → 5.6 | 5/0/0 |
| chrome 4 returning | 10 | 1,670.2 → 1,513.0 | 26.7 → 22.9 | 415.9 → 377.1 | 302.2 → 149.8 | 155.35 → 1.83 | 113.6 → 114.9 | 5.6 → 5.6 | 5/0/0 |

### Response and shutdown in milliseconds

Each time cell gives p50/p95. A cold result is a decoded frame for bare CLI, an empty window list at idle, or a verified screen change for a native or Chrome edit. Desktops in a pool start sequentially. Warm actions run concurrently, six per connected desktop. Explicit stop excludes disconnect, which is a separate pool time. The last column counts VMs by median cold latency.

| Work, count and profile | Starts per arm | Cold | Cold SD | Warm | Pool disconnect | Stop | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 10 | 796/1,751 → 780/3,874 | 323 → 1,024 | — | — | 196/200 → 143/145 | 2/0/3 |
| bare 1 returning | 10 | 761/798 → 668/740 | 91 → 69 | — | — | 196/205 → 144/149 | 5/0/0 |
| bare 2 fresh | 20 | 786/841 → 767/786 | 75 → 91 | — | — | 195/202 → 144/148 | 5/0/0 |
| bare 2 returning | 20 | 740/794 → 716/730 | 85 → 68 | — | — | 196/201 → 144/147 | 5/0/0 |
| bare 4 fresh | 40 | 788/844 → 767/783 | 74 → 75 | — | — | 196/201 → 143/148 | 5/0/0 |
| bare 4 returning | 40 | 750/800 → 636/727 | 90 → 62 | — | — | 197/201 → 143/150 | 5/0/0 |
| idle 1 fresh | 10 | 1,137/1,264 → 773/787 | 106 → 74 | 20/27 → 15/17 | 62.4/82.2 → 2.6/3.4 | 194/200 → 143/148 | 5/0/0 |
| idle 1 returning | 10 | 1,079/1,200 → 665/729 | 125 → 66 | 20/22 → 15/17 | 63.2/70.4 → 2.5/6.9 | 194/197 → 142/147 | 5/0/0 |
| idle 2 fresh | 20 | 1,133/1,194 → 770/776 | 107 → 77 | 24/31 → 20/26 | 126.6/144.5 → 5.0/5.9 | 193/198 → 142/146 | 5/0/0 |
| idle 2 returning | 20 | 1,098/1,209 → 663/728 | 130 → 65 | 24/32 → 20/26 | 124.5/148.6 → 4.9/6.4 | 194/200 → 142/148 | 5/0/0 |
| idle 4 fresh | 40 | 1,126/1,204 → 768/779 | 103 → 72 | 42/61 → 33/48 | 271.2/382.6 → 9.5/12.2 | 196/200 → 143/148 | 5/0/0 |
| idle 4 returning | 40 | 1,105/1,199 → 714/736 | 122 → 64 | 41/60 → 33/48 | 268.9/318.6 → 10.1/11.5 | 196/199 → 144/148 | 5/0/0 |
| native 1 fresh | 10 | 1,755/1,938 → 1,253/1,410 | 142 → 96 | 122/124 → 117/119 | 62.3/72.8 → 3.2/3.8 | 196/203 → 196/198 | 5/0/0 |
| native 1 returning | 10 | 1,696/1,850 → 1,117/1,267 | 129 → 85 | 122/124 → 117/119 | 61.2/70.8 → 3.3/3.7 | 195/197 → 193/198 | 5/0/0 |
| native 2 fresh | 20 | 1,755/1,851 → 1,280/1,304 | 120 → 92 | 125/133 → 121/128 | 128.4/159.8 → 7.6/10.4 | 196/201 → 197/207 | 5/0/0 |
| native 2 returning | 20 | 1,706/1,849 → 1,227/1,256 | 135 → 85 | 125/133 → 121/128 | 124.2/144.3 → 7.3/8.4 | 196/208 → 195/208 | 5/0/0 |
| native 4 fresh | 40 | 1,768/1,901 → 1,281/1,304 | 123 → 94 | 143/161 → 135/152 | 257.4/307.2 → 12.0/13.7 | 195/200 → 194/199 | 5/0/0 |
| native 4 returning | 40 | 1,760/1,840 → 1,224/1,258 | 143 → 79 | 143/161 → 134/152 | 255.8/385.2 → 12.1/13.1 | 195/200 → 195/199 | 5/0/0 |
| chrome 1 fresh | 10 | 2,994/3,478 → 1,922/7,401 | 298 → 1,781 | 122/124 → 117/118 | 69.4/76.5 → 6.1/7.4 | 300/356 → 252/362 | 4/0/1 |
| chrome 1 returning | 10 | 2,920/3,105 → 1,744/1,873 | 183 → 169 | 122/124 → 117/118 | 67.2/107.1 → 5.4/11.4 | 246/306 → 247/409 | 5/0/0 |
| chrome 2 fresh | 20 | 2,999/3,356 → 1,921/2,342 | 253 → 291 | 126/134 → 122/130 | 138.6/161.6 → 13.4/16.1 | 302/307 → 257/310 | 5/0/0 |
| chrome 2 returning | 20 | 2,956/3,109 → 1,628/1,877 | 184 → 172 | 126/134 → 121/129 | 136.2/148.6 → 13.1/16.6 | 247/308 → 248/360 | 5/0/0 |
| chrome 4 fresh | 40 | 3,079/3,369 → 2,026/2,541 | 253 → 304 | 145/166 → 137/156 | 303.8/436.3 → 32.4/39.7 | 249/310 → 251/313 | 5/0/0 |
| chrome 4 returning | 40 | 2,992/3,135 → 1,736/1,860 | 189 → 141 | 145/167 → 136/156 | 294.6/395.0 → 32.8/36.5 | 248/355 → 248/308 | 5/0/0 |

### Text and first screenshot

Each desktop makes one explicit view(0) call after its warm actions. It is the first screenshot for the connected worker. Native and Chrome traces first query the window list and the accessibility tree. Timings are p50/p95 in ms. The last three columns show the median component and whole-pool PSS after the trace in MiB. The idle worker can defer loading image libraries until this call.

| Work, count and profile | Calls each per arm | Windows | Tree | View | Fronts | Workers | Whole |
|---|---:|---:|---:|---:|---:|---:|---:|
| idle 1 fresh | 10 | — | — | 47.5/54.8 → 53.8/65.9 | 41.01 → 1.02 | 25.4 → 19.6 | 157.6 → 105.8 |
| idle 1 returning | 10 | — | — | 44.0/50.6 → 51.4/58.1 | 40.96 → 1.02 | 25.4 → 19.6 | 157.3 → 105.6 |
| idle 2 fresh | 20 | — | — | 44.9/51.3 → 52.4/61.3 | 79.95 → 1.39 | 46.6 → 38.1 | 276.4 → 177.6 |
| idle 2 returning | 20 | — | — | 46.2/52.2 → 53.5/60.4 | 79.89 → 1.40 | 46.6 → 38.1 | 276.1 → 177.7 |
| idle 4 fresh | 40 | — | — | 45.6/51.3 → 51.5/58.7 | 156.40 → 2.12 | 88.4 → 74.4 | 509.4 → 318.2 |
| idle 4 returning | 40 | — | — | 45.9/53.2 → 52.5/59.0 | 156.34 → 2.12 | 88.4 → 74.4 | 509.2 → 318.1 |
| native 1 fresh | 10 | 21.0/22.4 → 16.3/17.2 | 73.0/83.7 → 50.9/56.4 | 46.3/52.1 → 40.4/46.6 | 41.04 → 1.04 | 25.4 → 26.1 | 174.7 → 135.4 |
| native 1 returning | 10 | 21.3/22.4 → 16.5/17.3 | 73.4/82.1 → 50.7/56.8 | 46.4/52.7 → 41.2/47.6 | 41.04 → 1.04 | 25.4 → 26.0 | 174.8 → 135.4 |
| native 2 fresh | 20 | 21.6/22.4 → 16.3/17.2 | 74.6/81.8 → 50.7/56.9 | 48.4/53.4 → 42.3/48.1 | 80.05 → 1.44 | 46.7 → 48.1 | 308.4 → 231.0 |
| native 2 returning | 20 | 21.4/22.1 → 16.3/17.0 | 73.2/82.5 → 50.2/56.4 | 47.6/53.1 → 42.6/47.9 | 80.06 → 1.44 | 46.7 → 48.1 | 308.3 → 231.1 |
| native 4 fresh | 40 | 21.5/22.4 → 16.4/17.5 | 73.7/82.3 → 51.2/57.1 | 47.4/53.1 → 42.3/47.8 | 156.70 → 2.22 | 88.6 → 91.1 | 570.1 → 418.0 |
| native 4 returning | 40 | 21.7/22.6 → 16.4/17.2 | 74.9/85.8 → 51.2/57.9 | 47.5/54.1 → 41.9/48.5 | 156.71 → 2.22 | 88.6 → 91.1 | 570.0 → 418.1 |
| chrome 1 fresh | 10 | 21.7/22.5 → 16.4/18.0 | 101.2/111.1 → 84.8/89.6 | 48.8/61.9 → 43.0/49.0 | 41.13 → 1.07 | 37.1 → 37.6 | 684.6 → 642.4 |
| chrome 1 returning | 10 | 21.5/22.8 → 16.9/18.7 | 99.5/112.4 → 84.5/87.0 | 48.3/56.4 → 43.4/51.2 | 41.13 → 1.07 | 37.1 → 37.6 | 652.8 → 612.3 |
| chrome 2 fresh | 20 | 21.3/23.2 → 16.6/17.8 | 101.3/113.6 → 83.8/93.8 | 50.7/57.4 → 43.8/49.9 | 80.21 → 1.49 | 69.5 → 70.8 | 1,049.8 → 973.9 |
| chrome 2 returning | 20 | 22.1/22.6 → 16.4/18.0 | 102.2/112.8 → 83.3/89.3 | 50.9/56.7 → 43.8/50.2 | 80.23 → 1.49 | 69.5 → 70.8 | 1,003.9 → 926.8 |
| chrome 4 fresh | 40 | 22.0/23.1 → 16.9/17.9 | 102.3/111.9 → 84.3/91.4 | 50.4/56.0 → 44.1/50.5 | 156.98 → 2.33 | 133.5 → 136.2 | 1,767.7 → 1,620.4 |
| chrome 4 returning | 40 | 22.2/23.4 → 16.8/18.2 | 103.7/111.9 → 84.3/89.1 | 50.3/56.0 → 43.2/49.5 | 157.02 → 2.33 | 133.6 → 136.1 | 1,695.1 → 1,537.3 |

### Installed browser and display costs

One simple Chrome page per desktop in the base comparison. Process counts, component PSS in MiB and host counters are pool medians. The host columns measure the whole VM and can include other activity. The host swap change is independent of process SwapPss.

| Work, count and profile | Chrome | Playwright | Display | Processes | Chrome processes | Host PSI some µs | Available MiB | Swap Δ MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| chrome 1 fresh | 405.4 → 403.8 | 109.9 → 109.3 | 68.5 → 68.7 | 38.0 → 38.0 | 16.0 → 16.0 | 0 → 0 | 14,511 → 14,562 | 0 → 0 |
| chrome 1 returning | 374.3 → 373.3 | 109.8 → 109.2 | 68.6 → 68.7 | 34.0 → 34.0 | 12.0 → 12.0 | 0 → 0 | 14,558 → 14,605 | 0 → 0 |
| chrome 2 fresh | 577.9 → 594.0 | 169.3 → 169.4 | 116.9 → 117.1 | 73.0 → 74.0 | 31.0 → 32.0 | 0.5 → 0.5 | 14,122 → 14,191 | 0 → 0 |
| chrome 2 returning | 531.3 → 531.9 | 169.9 → 168.6 | 117.2 → 117.0 | 66.0 → 66.0 | 24.0 → 24.0 | 1 → 1 | 14,209 → 14,281 | 0 → 0 |
| chrome 4 fresh | 914.0 → 931.9 | 288.8 → 287.8 | 212.4 → 212.6 | 143.0 → 144.0 | 61.0 → 62.0 | 0 → 0 | 13,350 → 13,487 | 0 → 0 |
| chrome 4 returning | 839.5 → 837.0 | 288.9 → 287.2 | 212.5 → 212.3 | 130.0 → 130.0 | 48.0 → 48.0 | 0 → 0 | 13,489 → 13,633 | 0 → 0 |

### First Chrome use on each comparison VM

The base comparison opens one fresh Chrome desktop after the nonbrowser cases. Each VM has four such fresh starts, one per arm cycle. Only the first uses Chrome before the other arm has launched it. The table keeps its measured latency, user-slice I/O pressure time and major page faults. The last two columns show medians for the remaining fresh starts of each arm on that VM. They illustrate the order effect and have unequal counts. Every first use remains in the comparison above. I/O stalls can overlap other work and cannot be subtracted as a correction.

| VM run | First | Cold ms | Activation ms | I/O some ms | Major faults | Later A ms | Later B ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 49062542449 | B | 3,231 | 605 | 1,135 | 2,886 | 3,157 | 1,946 |
| 49062544243 | A | 3,478 | 632 | 413 | 1,826 | 3,149 | 2,016 |
| 49062545916 | B | 1,826 | 477 | 289 | 2,890 | 2,610 | 1,567 |
| 49062571683 | A | 3,329 | 485 | 666 | 714 | 2,788 | 1,628 |
| 49062573635 | B | 7,401 | 621 | 4,385 | 2,925 | 2,970 | 1,898 |

### CPU seconds, peaks and disk

Each value is the pool median. Idle covers eight seconds after a six-second settle. Trace includes the six warm calls, text checks and a screenshot. Whole lifecycle includes start, verification, idle, queue or handoff when applicable, and cleanup. The user slice includes the manager, shared services, browser children and short-lived helpers. Direct CPU is an attribution estimate from observed process and waited-child counters. See the [accounting rules](verification.md#reproduce-the-resource-comparison). Peak is growth of the user-slice high-water mark in MiB. Disk is the net allocation change after stop in MiB.

| Work, count and profile | Start | Idle | Direct idle | Trace | Direct trace | Lifecycle | Peak growth | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 0.93 → 0.92 | 0.003 → 0.004 | 0 → 0 | — | — | 1.17 → 1.13 | 75.4 → 69.6 | 0.1 → 0.1 |
| bare 1 returning | 0.88 → 0.83 | 0.003 → 0.003 | 0 → 0 | — | — | 1.13 → 1.04 | 75.1 → 69.5 | 0.01 → 0.01 |
| bare 2 fresh | 1.85 → 1.79 | 0.004 → 0.003 | 0 → 0 | — | — | 2.33 → 2.20 | 136.9 → 125.3 | 0.3 → 0.3 |
| bare 2 returning | 1.77 → 1.68 | 0.004 → 0.004 | 0 → 0 | — | — | 2.25 → 2.09 | 135.6 → 125.0 | 0.02 → 0.02 |
| bare 4 fresh | 3.75 → 3.59 | 0.006 → 0.005 | 0 → 0 | — | — | 4.73 → 4.39 | 258.6 → 235.9 | 0.6 → 0.6 |
| bare 4 returning | 3.57 → 3.30 | 0.006 → 0.005 | 0 → 0 | — | — | 4.54 → 4.08 | 257.5 → 234.7 | 0.05 → 0.05 |
| idle 1 fresh | 1.28 → 0.88 | 0.003 → 0.003 | 0 → 0 | 0.171 → 0.142 | 0.141 → 0.124 | 1.73 → 1.23 | 123.8 → 77.1 | 0.1 → 0.1 |
| idle 1 returning | 1.22 → 0.82 | 0.003 → 0.004 | 0 → 0 | 0.170 → 0.143 | 0.145 → 0.119 | 1.69 → 1.18 | 122.9 → 76.3 | 0 → 0 |
| idle 2 fresh | 2.58 → 1.79 | 0.004 → 0.003 | 0 → 0 | 0.338 → 0.288 | 0.292 → 0.242 | 3.52 → 2.49 | 243.1 → 150.6 | 0.2 → 0.2 |
| idle 2 returning | 2.46 → 1.66 | 0.004 → 0.004 | 0 → 0 | 0.343 → 0.288 | 0.298 → 0.242 | 3.40 → 2.37 | 246.9 → 155.3 | 0 → 0 |
| idle 4 fresh | 5.11 → 3.48 | 0.006 → 0.006 | 0 → 0 | 0.697 → 0.572 | 0.602 → 0.500 | 7.03 → 4.85 | 482.9 → 298.1 | 0.5 → 0.5 |
| idle 4 returning | 4.99 → 3.29 | 0.006 → 0.006 | 0 → 0 | 0.697 → 0.588 | 0.600 → 0.511 | 6.91 → 4.71 | 487.5 → 297.9 | 0 → 0 |
| native 1 fresh | 1.53 → 1.16 | 0.009 → 0.009 | 0 → 0 | 0.303 → 0.231 | 0.249 → 0.177 | 2.61 → 2.10 | 163.6 → 126.6 | 0.1 → 0.1 |
| native 1 returning | 1.47 → 1.10 | 0.009 → 0.010 | 0 → 0 | 0.305 → 0.235 | 0.240 → 0.179 | 2.59 → 2.05 | 163.4 → 126.4 | 0.004 → 0.004 |
| native 2 fresh | 3.09 → 2.40 | 0.014 → 0.014 | 0 → 0 | 0.602 → 0.459 | 0.485 → 0.354 | 5.66 → 4.60 | 277.2 → 203.0 | 0.2 → 0.2 |
| native 2 returning | 2.99 → 2.28 | 0.015 → 0.014 | 0 → 0 | 0.598 → 0.458 | 0.474 → 0.343 | 5.53 → 4.46 | 276.3 → 202.3 | 0 → 0 |
| native 4 fresh | 6.30 → 4.85 | 0.019 → 0.020 | 0 → 0 | 1.200 → 0.917 | 0.961 → 0.717 | 8.88 → 6.89 | 549.9 → 399.6 | 0.5 → 0.5 |
| native 4 returning | 6.12 → 4.57 | 0.019 → 0.021 | 0 → 0 | 1.213 → 0.925 | 0.973 → 0.719 | 8.72 → 6.61 | 549.0 → 401.1 | 0 → 0 |
| chrome 1 fresh | 3.00 → 2.80 | 0.034 → 0.033 | 0 → 0 | 0.389 → 0.320 | 0.283 → 0.205 | 4.85 → 4.48 | 412.8 → 374.0 | 7.2 → 7.2 |
| chrome 1 returning | 2.89 → 2.60 | 0.029 → 0.029 | 0 → 0 | 0.389 → 0.321 | 0.281 → 0.205 | 3.87 → 3.48 | 374.3 → 337.0 | 0.1 → 0.1 |
| chrome 2 fresh | 7.11 → 6.13 | 0.076 → 0.064 | 0 → 0 | 0.775 → 0.648 | 0.549 → 0.408 | 9.86 → 8.92 | 809.8 → 737.3 | 14.4 → 14.4 |
| chrome 2 returning | 5.86 → 5.10 | 0.062 → 0.055 | 0 → 0 | 0.784 → 0.623 | 0.555 → 0.411 | 7.88 → 6.76 | 731.3 → 658.5 | 0.2 → 0.2 |
| chrome 4 fresh | 15.30 → 14.20 | 0.166 → 0.155 | 0 → 0 | 1.597 → 1.316 | 1.119 → 0.830 | 19.99 → 18.47 | 1,599.2 → 1,459.4 | 28.8 → 28.8 |
| chrome 4 returning | 12.16 → 10.75 | 0.098 → 0.097 | 0 → 0 | 1.630 → 1.281 | 1.138 → 0.825 | 16.03 → 13.95 | 1,451.8 → 1,298.3 | 0.4 → 0.4 |

### Queued admission and human takeover

Queue tests add a third request with two occupied slots. Time includes deliberately retiring one client. The other desktop must retain its verified content. Handoff tests on one native desktop measure the listener, the parked session and the first confirmed response after explicit release. The external viewer is tested separately. Time cells give p50/p95 in ms.

| Profile | Trials each per arm | Queue | Free to ready | Handoff | Release | Parked MiB | Parked CPU s / 8 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| fresh | 10 | 998/1,056 → 916/952 | 652/706 → 633/667 | 316/349 → 313/426 | 76/85 → 72/79 | 202.2 → 163.1 | 0.009 → 0.009 |
| returning | 10 | 992/1,058 → 920/939 | 646/708 → 639/644 | 317/337 → 305/330 | 75/83 → 71/80 | 202.3 → 163.1 | 0.009 → 0.010 |

### Three-tab Chrome with Playwright

The local catalog requires a receipt, CSV, iframe interaction, saved edits and a rendered canvas. Cold time covers a verified initial download and three usable tabs. Each web trace performs four orders per desktop. Pressure traces use two desktops and 16 orders each. Endurance uses two desktops and 97 orders each over at least 32 minutes. Settled and active are whole PSS before and after the trace. Retained follows 30 seconds of quiet. All memory columns are in MiB.

| Case | Pools per arm | Settled | Active | Active SD | Retained | Active + SwapPss | Slice peak | Active lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 12 | 770.1 → 722.3 | 816.1 → 770.2 | 10.3 → 10.7 | 756.1 → 710.5 | 816.1 → 770.2 | 1,716.8 → 1,672.9 | 6/0/0 |
| 1 returning | 12 | 742.5 → 693.6 | 788.7 → 743.7 | 7.3 → 9.6 | 735.2 → 689.1 | 788.7 → 743.7 | 1,697.2 → 1,650.2 | 6/0/0 |
| 2 fresh | 12 | 1,215.2 → 1,134.8 | 1,290.6 → 1,199.6 | 13.1 → 9.1 | 1,189.8 → 1,096.7 | 1,290.6 → 1,199.6 | 2,241.7 → 2,157.4 | 6/0/0 |
| 2 returning | 12 | 1,176.8 → 1,085.1 | 1,258.5 → 1,163.1 | 12.2 → 14.1 | 1,149.0 → 1,058.9 | 1,258.5 → 1,163.1 | 2,203.5 → 2,105.0 | 6/0/0 |
| 4 fresh | 12 | 2,095.4 → 1,916.4 | 2,233.2 → 2,051.4 | 11.7 → 20.2 | 2,046.9 → 1,863.6 | 2,233.2 → 2,051.4 | 3,262.4 → 3,096.6 | 6/0/0 |
| 4 returning | 12 | 2,025.4 → 1,851.0 | 2,163.5 → 2,008.4 | 29.1 → 29.3 | 1,972.7 → 1,789.1 | 2,163.5 → 2,008.4 | 3,195.0 → 3,000.7 | 6/0/0 |
| endurance | 2 | 1,223.6 → 1,133.1 | 1,247.8 → 1,172.9 | 5.6 → 26.5 | 1,221.8 → 1,146.4 | 1,247.8 → 1,172.9 | 2,066.2 → 1,984.6 | 2/0/0 |
| pressure | 4 | 806.8 → 727.2 | 865.8 → 838.9 | 93.4 → 68.9 | 845.0 → 755.4 | 1,205.6 → 1,180.8 | 2,045.2 → 1,934.6 | 1/0/1 |
| budget | 8 | 1,069.6 → 1,045.4 | 1,080.4 → 1,070.0 | 2.8 → 17.7 | 1,069.1 → 1,001.4 | 1,080.4 → 1,070.0 | 2,045.2 → 1,965.9 | 4/0/0 |
| reclaim | 8 | 1,077.3 → 988.2 | 1,103.7 → 1,008.4 | 4.1 → 4.1 | 1,083.7 → 996.9 | 1,103.7 → 1,008.4 | 2,048.3 → 1,952.9 | 4/0/0 |

Active components and process counts are pool medians. The display column includes TigerVNC and the main XFCE processes. A fractional count is a median of integer counts. Disk is net allocation after shutdown in MiB.

| Case | OwnDesk | Display | Chrome | Node driver | Processes | Chrome processes | Renderers | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 94.6 → 47.4 | 68.4 → 68.4 | 531.0 → 531.8 | 109.7 → 109.6 | 41.0 → 41.0 | 19.0 → 19.0 | 9.0 → 9.0 | 7.3 → 7.3 |
| 1 returning | 94.6 → 47.4 | 68.6 → 68.5 | 505.2 → 504.2 | 109.7 → 109.8 | 37.0 → 37.0 | 15.0 → 15.0 | 5.0 → 5.0 | 0.1 → 0.1 |
| 2 fresh | 182.4 → 89.3 | 116.7 → 117.0 | 806.8 → 806.7 | 169.5 → 169.4 | 79.0 → 79.0 | 37.0 → 37.0 | 17.0 → 17.0 | 14.5 → 14.5 |
| 2 returning | 182.3 → 89.2 | 116.7 → 117.0 | 775.6 → 770.5 | 169.9 → 169.9 | 72.0 → 72.0 | 30.0 → 30.0 | 10.0 → 10.0 | 0.3 → 0.3 |
| 4 fresh | 347.2 → 173.2 | 212.5 → 212.6 | 1,352.8 → 1,349.5 | 289.4 → 288.8 | 154.0 → 154.0 | 72.0 → 72.0 | 32.0 → 32.0 | 29.1 → 29.1 |
| 4 returning | 354.8 → 171.2 | 212.6 → 212.7 | 1,284.3 → 1,310.2 | 289.6 → 288.8 | 142.0 → 142.0 | 60.0 → 60.0 | 20.0 → 20.0 | 0.6 → 0.6 |
| endurance | 167.5 → 89.7 | 116.8 → 117.1 | 776.1 → 779.1 | 170.6 → 170.2 | 80.0 → 80.0 | 38.0 → 38.0 | 16.0 → 16.0 | 60.7 → 60.7 |
| pressure | 138.6 → 63.7 | 42.6 → 42.7 | 564.0 → 623.1 | 113.2 → 93.6 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 14.6 → 14.6 |
| budget | 182.3 → 89.1 | 111.1 → 111.0 | 602.6 → 684.1 | 170.1 → 168.4 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 22.8 → 14.7 |
| reclaim | 182.4 → 89.1 | 110.4 → 110.6 | 627.4 → 623.0 | 169.3 → 169.9 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 20.7 → 14.8 |

Times are p50/p95 in milliseconds and CPU is median seconds. Individual order timings include the requested operations on one desktop. The controller separately checks saved state and the final rendering. Lifetime CPU includes initialization and shutdown. The endurance interval includes the scheduled gaps.

| Case | Cold | Orders per arm | Order | Order SD | Trace CPU | Direct trace CPU | Lifetime CPU | Stop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 3,624/14,607 → 2,531/15,290 | 48 | 367/547 → 366/483 | 70 → 65 | 1.80 → 1.79 | 0.19 → 0.19 | 8.02 → 7.72 | 410/530 → 394/528 |
| 1 returning | 3,413/3,706 → 2,254/2,570 | 48 | 371/475 → 365/452 | 42 → 189 | 1.77 → 1.79 | 0.19 → 0.19 | 6.94 → 6.42 | 377/2,347 → 386/3,350 |
| 2 fresh | 3,577/4,458 → 2,620/3,162 | 96 | 506/609 → 488/605 | 56 → 58 | 3.79 → 3.63 | 0.38 → 0.37 | 16.44 → 15.41 | 372/457 → 372/443 |
| 2 returning | 3,454/3,632 → 2,287/2,561 | 96 | 492/591 → 492/589 | 52 → 50 | 3.64 → 3.64 | 0.38 → 0.38 | 14.04 → 12.90 | 359/380 → 367/435 |
| 4 fresh | 3,586/5,498 → 2,829/3,286 | 192 | 878/1,078 → 872/1,083 | 148 → 122 | 7.80 → 7.66 | 0.77 → 0.75 | 33.46 → 31.11 | 375/441 → 370/440 |
| 4 returning | 3,440/3,644 → 2,270/2,678 | 192 | 871/1,085 → 851/1,029 | 101 → 100 | 7.67 → 7.59 | 0.78 → 0.75 | 28.23 → 25.98 | 368/718 → 366/436 |
| endurance | 3,389/4,485 → 2,956/9,310 | 388 | 444/518 → 437/512 | 54 → 53 | 81.25 → 80.61 | 5.75 → 4.64 | 92.94 → 91.63 | 384/426 → 362/434 |
| pressure | 3,126/11,854 → 2,059/14,105 | 128 | 399/608 → 384/640 | 70 → 85 | 10.83 → 10.08 | 0.84 → 0.70 | 22.09 → 20.62 | 337/344 → 339/396 |
| budget | 3,309/13,121 → 2,593/13,654 | 256 | 1,993/6,612 → 481/3,874 | 1,949 → 1,065 | 48.12 → 21.40 | 1.11 → 0.87 | 67.58 → 32.68 | 450/1,297 → 356/469 |
| reclaim | 3,818/22,591 → 2,921/12,310 | 256 | 1,863/5,937 → 1,618/6,032 | 2,036 → 1,877 | 44.76 → 39.81 | 1.13 → 0.94 | 62.89 → 56.52 | 443/727 → 445/714 |

### Memory pressure

MemoryHigh is a reclaim threshold. The 840 MiB case permits swap. The 1,000 MiB case includes the supervisors in the desktop slice. The 920 MiB case excludes them from that slice. Both latter cases set the slice swap limit to zero. Whole PSS still includes those processes. Pressure applies after launch. The table reports medians of the per-trace deltas, sampled swap maximum and available host memory at settle. PSI is pressure stall time. Some and full periods overlap.

| Case and MiB | Swap MiB | High events | Some s | Full s | Major faults | Host some s | Available MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| pressure 840 | 347.8 → 361.7 | 436 → 472 | 0.354 → 0.266 | 0.330 → 0.238 | 40,994 → 45,248 | 0.318 → 0.233 | 13,820 → 13,920 |
| budget 1000 | 0 → 0 | 52,742 → 10,544 | 18.633 → 4.632 | 17.587 → 4.256 | 261,818 → 53,493 | 18.226 → 4.459 | 13,908 → 13,977 |
| reclaim 920 | 0 → 0 | 35,650 → 31,951 | 14.574 → 13.434 | 13.505 → 12.308 | 177,402 → 165,598 | 14.205 → 13.043 | 13,892 → 13,929 |

### Simultaneous first input

The event count includes every recorded row, even from a failed or partial VM. Timings are p50/p95 for correct inputs on complete series only. The CPU figure is the median for a simultaneous group. Each group must produce one trusted insertion in the intended foreground tab per desktop, with the prior editor untouched. A failed setup can leave planned rows missing.

| Plan | Desktops and profile | A correct | B correct | Timed A / B | A ms | B ms | Series CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| first | 1 alone fresh | 8/8 | 8/8 | 8 / 8 | 2,863/12,895 | 1,979/16,345 | 3.07 → 3.02 |
| first | 1 alone returning | 8/8 | 8/8 | 8 / 8 | 2,644/2,811 | 1,739/2,006 | 2.63 → 2.70 |
| first | 1 editor fresh | 8/8 | 8/8 | 8 / 8 | 3,171/3,317 | 2,176/2,462 | 3.23 → 3.24 |
| first | 1 editor returning | 8/8 | 8/8 | 8 / 8 | 3,111/3,255 | 2,013/2,218 | 2.96 → 2.96 |
| first | 2 alone fresh | 16/16 | 16/16 | 16 / 16 | 3,501/3,867 | 3,171/3,681 | 6.28 → 6.24 |
| first | 2 alone returning | 16/16 | 16/16 | 16 / 16 | 3,129/3,676 | 2,863/3,304 | 5.65 → 5.62 |
| first | 2 editor fresh | 16/16 | 16/16 | 16 / 16 | 3,908/4,516 | 3,489/4,028 | 6.93 → 6.74 |
| first | 2 editor returning | 16/16 | 16/16 | 16 / 16 | 3,726/4,205 | 3,138/3,620 | 6.27 → 6.11 |
| first | 4 alone fresh | 32/32 | 32/32 | 32 / 32 | 6,399/7,613 | 6,353/7,612 | 13.23 → 13.18 |
| first | 4 alone returning | 32/32 | 32/32 | 32 / 32 | 5,952/6,942 | 5,714/6,938 | 12.18 → 12.04 |
| first | 4 editor fresh | 32/32 | 32/32 | 32 / 32 | 6,991/8,368 | 6,923/8,099 | 14.44 → 14.26 |
| first | 4 editor returning | 32/32 | 32/32 | 32 / 32 | 6,169/7,866 | 6,410/7,426 | 13.29 → 13.08 |
| first-pressure | 1 alone fresh | 8/8 | 8/8 | 6 / 6 | 3,487/18,157 | 3,204/11,307 | 3.06 → 3.05 |
| first-pressure | 1 alone returning | 8/8 | 8/8 | 6 / 6 | 3,495/3,714 | 3,387/3,624 | 2.73 → 2.87 |
| first-pressure | 1 editor fresh | 8/8 | 8/8 | 6 / 6 | 3,920/4,185 | 3,687/3,864 | 3.43 → 3.39 |
| first-pressure | 1 editor returning | 8/8 | 8/8 | 6 / 6 | 3,696/4,006 | 3,320/3,750 | 2.94 → 2.97 |
| first-pressure | 2 alone fresh | 16/16 | 16/16 | 12 / 12 | 4,146/5,084 | 3,759/4,745 | 5.87 → 5.99 |
| first-pressure | 2 alone returning | 16/16 | 16/16 | 12 / 12 | 4,102/4,407 | 3,815/4,567 | 5.23 → 5.30 |
| first-pressure | 2 editor fresh | 16/16 | 16/16 | 12 / 12 | 4,563/5,439 | 4,247/5,023 | 6.42 → 6.34 |
| first-pressure | 2 editor returning | 16/16 | 16/16 | 12 / 12 | 4,751/5,192 | 3,996/4,736 | 5.54 → 5.71 |
| first-pressure | 4 alone fresh | 32/32 | 32/32 | 24 / 24 | 6,595/9,950 | 6,643/9,657 | 12.05 → 12.64 |
| first-pressure | 4 alone returning | 31/32 | 32/32 | 23 / 24 | 6,250/8,564 | 5,935/8,451 | 11.78 → 10.58 |
| first-pressure | 4 editor fresh | 32/32 | 32/32 | 24 / 24 | 7,357/11,695 | 6,899/10,530 | 13.25 → 13.11 |
| first-pressure | 4 editor returning | 28/28 | 32/32 | 24 / 24 | 6,568/8,913 | 6,292/8,714 | 11.37 → 11.14 |

### Separate four-desktop diagnostics

Two full minutes after sending the same key to all four displays together. Each arm must return four correct acknowledgments. CPU is in seconds. Final PSS is in MiB. Timer indicates whether the reaper fired during minute two. The diagnostic includes extra instrumentation. No timing samples from this job enter the main comparison.

| Run | Build | Workload | First min | Second min | Total | Direct min 2 | App min 2 | Timer | End PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49062828143 | 3850c0f | native | 0.052 | 0.018 | 0.070 | 0 | 0 | 0 | 547.1 |
| 49062828143 | 3850c0f | chrome | 0.646 | 0.780 | 1.426 | 0 | 0.513 | 1 | 1,674.5 |
| 49062828143 | b1ab44b | native | 0.057 | 0.128 | 0.185 | 0 | 0 | 1 | 396.6 |
| 49062828143 | b1ab44b | chrome | 1.278 | 1.362 | 2.641 | 0 | 1.099 | 1 | 1,537.1 |
| 49062829985 | b1ab44b | native | 0.073 | 0.026 | 0.099 | 0 | 0 | 0 | 396.2 |
| 49062829985 | b1ab44b | chrome | 1.856 | 2.023 | 3.878 | 0 | 1.775 | 1 | 1,532.8 |
| 49062829985 | 3850c0f | native | 0.073 | 0.169 | 0.242 | 0 | 0 | 1 | 547.6 |
| 49062829985 | 3850c0f | chrome | 1.790 | 2.941 | 4.731 | 0 | 2.590 | 1 | 1,686.4 |

Five low-entropy and five high-entropy screenshots on each returning connection after native and browser use. The earlier rc.1 report used a fresh default connection. Medians of wall time and retained PSS change relative to the start of each class are shown for each class. The last columns cover total allocated MiB in the separate four-profile disk probe after the first and fourth stops.

| Run | Build | Flat ms | Front Δ MiB | Worker Δ MiB | Detailed ms | Front Δ MiB | Worker Δ MiB | Disk 1 | Disk 4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49062828143 | 3850c0f | 26.62 | 0.15 | -0.05 | 199.89 | 8.14 | 0.07 | 28.75 | 29.55 |
| 49062828143 | b1ab44b | 21.57 | 0.05 | -0.05 | 163.37 | 0.13 | 0 | 28.75 | 28.46 |
| 49062829985 | b1ab44b | 33.59 | 0.05 | -0.05 | 271.97 | 0.13 | -0.003 | 28.75 | 29.28 |
| 49062829985 | 3850c0f | 39.77 | 0.15 | -0.05 | 264.46 | 8.13 | 0.07 | 28.75 | 29.33 |

## Failed and incomplete workflows

Follow a run number to the retained job diagnostics. These contain the last numeric events and source locations only. The row count column gives recorded observations / planned observations. The missing count includes any records lost before writing, even when a job started. Complete first-input series with misses include the corresponding misses. The other incomplete or failed jobs supply no pooled performance estimate.

| Run | Control | Plan | First | Rows | Included | Evidence |
|---|---:|---:|---:|---:|---:|---:|
| [49063518767](evidence/round2/failures/49063518767-web.txt) | main | web | A | 12/24 | no | B trace AssertionError, 12 order times, 28.6 s |
| [49063585991](evidence/round2/failures/49063585991-pressure.txt) | main | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 72.5 s, X11 files remained |
| [49064497042](evidence/round2/failures/49064497042-reclaim.txt) | main | reclaim | A | 1/4 | no | A trace AssertionError, 0 order times, 128.4 s |
| [49064498986](evidence/round2/failures/49064498986-reclaim.txt) | main | reclaim | B | 4/4 | no | A trace ValueError, 32 order times, 316.7 s |
| [49064500958](evidence/round2/failures/49064500958-reclaim.txt) | main | reclaim | A | 1/4 | no | A trace AssertionError, 0 order times, 138.2 s |
| [49064502979](evidence/round2/failures/49064502979-reclaim.txt) | main | reclaim | B | 2/4 | no | A quiet ValueError, 32 order times, 315.2 s |
| [49064155550](evidence/round2/failures/49064155550-budget.txt) | main | budget | A | 1/4 | no | A trace AssertionError, 0 order times, 137.2 s |
| [49064157286](evidence/round2/failures/49064157286-budget.txt) | main | budget | B | 2/4 | no | A trace AssertionError, 0 order times, 127.3 s |
| [49064159140](evidence/round2/failures/49064159140-budget.txt) | main | budget | A | 1/4 | no | A trace AssertionError, 0 order times, 130.3 s |
| [49064160888](evidence/round2/failures/49064160888-budget.txt) | main | budget | B | 2/4 | no | A trace AssertionError, 0 order times, 127.0 s |
| [49065488935](evidence/round2/failures/49065488935-first-pressure.txt) | main | first-pressure | A | 112/112 | yes | A missed 3/56 |
| [49065490847](evidence/round2/failures/49065490847-first-pressure.txt) | main | first-pressure | B | 58/112 | no | A missing 54, X11 files remained |
| [49065492817](evidence/round2/failures/49065492817-first-pressure.txt) | main | first-pressure | A | 112/112 | yes | A missed 7/56 |
| [49065494788](evidence/round2/failures/49065494788-first-pressure.txt) | main | first-pressure | B | 67/112 | no | A missing 45, X11 files remained |
| [49062575387](evidence/round2/failures/49062575387-compare.txt) | optimized | compare | A | 1/96 | no | A teardown AssertionError, 16.1 s, X11 files remained |
| [49063596595](evidence/round2/failures/49063596595-pressure.txt) | optimized | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 62.9 s, X11 files remained |
| [49063598604](evidence/round2/failures/49063598604-pressure.txt) | optimized | pressure | A | 1/4 | no | A teardown AssertionError, 32 order times, 64.9 s, X11 files remained |
| [49065514183](evidence/round2/failures/49065514183-first-pressure.txt) | optimized | first-pressure | A | 112/112 | yes | A missed 1/56 |
| [49065516169](evidence/round2/failures/49065516169-first-pressure.txt) | optimized | first-pressure | B | 108/112 | no | A missing 4, X11 files remained |

Individual traces from rejected pressure pairs are shown below solely to identify the point of failure. Missing measurements stay blank or use a dash. Last PSS may precede a failure by many seconds. The maximum swap is the largest value actually sampled at checkpoints in the desktop cgroup. SwapPss and whole PSS are separate process measures. A completed trace on a rejected VM contributes no matched speedup.

| Run | Control | Plan | Arm | Round | Order times | Phase | Last PSS MiB | Peak swap sample MiB | Elapsed s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49063585991 | main | pressure | B | 0 | 32 | done | 915.5 | 392.4 | 72.07 |
| 49063585991 | main | pressure | A | 1 | 32 | teardown | 960.2 | 588.2 | 72.50 |
| 49064497042 | main | reclaim | A | 0 | 0 | trace | — | — | 128.41 |
| 49064498986 | main | reclaim | B | 0 | 32 | done | 1,004.8 | 0 | 100.82 |
| 49064498986 | main | reclaim | A | 1 | 32 | done | 1,104.2 | 0 | 317.89 |
| 49064498986 | main | reclaim | B | 2 | 32 | done | 1,016.3 | 0 | 81.11 |
| 49064498986 | main | reclaim | A | 3 | 32 | trace | 1,111.4 | 0 | 316.69 |
| 49064500958 | main | reclaim | A | 0 | 0 | trace | — | — | 138.19 |
| 49064502979 | main | reclaim | B | 0 | 32 | done | 1,005.1 | 0 | 89.57 |
| 49064502979 | main | reclaim | A | 1 | 32 | quiet | 1,111.5 | 0 | 315.16 |
| 49064155550 | main | budget | A | 0 | 0 | trace | — | — | 137.20 |
| 49064157286 | main | budget | B | 0 | 32 | done | 1,065.7 | 0 | 75.23 |
| 49064157286 | main | budget | A | 1 | 0 | trace | — | — | 127.32 |
| 49064159140 | main | budget | A | 0 | 0 | trace | — | — | 130.31 |
| 49064160888 | main | budget | B | 0 | 32 | done | 1,029.6 | 0 | 81.14 |
| 49064160888 | main | budget | A | 1 | 0 | trace | — | — | 126.97 |
| 49063596595 | optimized | pressure | B | 0 | 32 | done | 903.0 | 478.5 | 65.92 |
| 49063596595 | optimized | pressure | A | 1 | 32 | teardown | 977.6 | 404.7 | 62.93 |
| 49063598604 | optimized | pressure | A | 0 | 32 | teardown | 981.2 | 414.3 | 64.87 |

## Runner inventory

Public GitHub-hosted Ubuntu 24.04. Every timed VM assigned the disposable user to two logical CPUs on distinct cores with a two-CPU quota. These virtual machines have more RAM than many laptops. The inventory covers jobs with a recorded runner, including partial ones. The separate instrumented profile artifacts omit this block.

| CPU model | VMs |
|---|---:|
| AMD EPYC 7763 64-Core Processor | 17 |
| AMD EPYC 9V45 96-Core Processor | 13 |
| AMD EPYC 9V74 80-Core Processor | 12 |
| INTEL(R) XEON(R) PLATINUM 8573C | 11 |
| Intel(R) Xeon(R) 6973P-C | 1 |
| Intel(R) Xeon(R) 6975P-C | 14 |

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

Recorded host memory 15,702–15,984 MiB. CPU assignments 0 and 1 on 14 VMs, 0 and 2 on 54 VMs.

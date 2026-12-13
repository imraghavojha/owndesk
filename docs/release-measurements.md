# Release measurements

[Return to review](round2.md) · [Reproduce](verification.md#release-candidate) · [Attempts](evidence/round2/attempts.csv) · [Run IDs and record digests](evidence/round2/runs.csv)

Each arrow reads control A → frozen candidate B. Use the paired columns within one section. The two sets ran on different VMs. A dash indicates an unavailable or inapplicable measurement. Each VM alternated the installations and kept the workload and limits fixed. A row reports pooled medians unless labeled otherwise. SD is the sample standard deviation. A p95 from fewer than 20 observations is the maximum. Desktops and repeated inputs on the same VM are correlated. Values are rounded after aggregation. Independent medians need not sum to the median of the whole.

Whole memory includes shared user services and browser children. Direct OwnDesk includes the front, worker, launcher, session and clipboard helpers. The display, apps and Playwright are additional costs. See the [complete accounting definitions](verification.md#reproduce-the-resource-comparison).

[Original main](#original-main) · [Previous optimized release](#previous-optimized-release) · [Failed workflows](#failed-and-incomplete-workflows) · [Runner inventory](#runner-inventory)

## Original main

A is `7235f46117b46d11222d0162d95fe602c10c90d2`. B is `e34dc636a937afc60cfca2ed12c47369eeb73c3c`.

The recorded outcomes include failures and partial VMs. Rows are pool samples in compare, trace sessions for the web plans, complete diagnostic arms in profile and individual attempted inputs in first. The matched column counts complete series used for timing, including complete first-input series with missed actions. Missing counts planned rows absent from the log. A rejected measurement or teardown failure can fail CI even with no negative grade in the recorded rows.

| Suite | VMs | CI passed | Matched | A successful / recorded | B successful / recorded | Missing |
|---|---:|---:|---:|---:|---:|---:|
| compare | 6 | 6 | 6 | 288/288 | 288/288 | 0 |
| profile | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| web | 6 | 5 | 5 | 70/71 | 72/72 | 1 |
| pressure | 4 | 0 | 0 | 0/4 | 2/2 | 10 |
| reclaim | 4 | 0 | 0 | 0/4 | 2/2 | 10 |
| budget | 4 | 0 | 0 | 0/4 | 2/2 | 10 |
| endurance | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| first | 4 | 4 | 4 | 224/224 | 224/224 | 0 |
| first-pressure | 4 | 2 | 2 | 159/161 | 224/224 | 63 |

### Settled PSS in MiB

Each row gives the whole pool, the sample SD of that total, the typical single desktop excluding shared services, direct OwnDesk processes across the pool, and components. The last column counts VMs where the candidate's median whole PSS was lower, equal or higher. Each VM contributes two samples per arm per row. The CLI-only workload has no MCP processes.

| Work, count and profile | Pools per arm | Whole | SD | One desktop | OwnDesk | Fronts | Workers | Shared | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 151.0 → 85.1 | 1.0 → 0.5 | 145.3 → 79.5 | 9.1 → 2.9 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 1 returning | 12 | 148.1 → 85.0 | 0.7 → 0.5 | 142.4 → 79.4 | 9.1 → 2.9 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 2 fresh | 12 | 231.1 → 138.1 | 0.6 → 0.5 | 112.7 → 66.2 | 17.8 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 2 returning | 12 | 225.4 → 138.0 | 0.3 → 0.4 | 109.9 → 66.2 | 17.8 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 4 fresh | 12 | 388.3 → 241.5 | 0.2 → 0.3 | 95.6 → 58.9 | 34.7 → 10.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 4 returning | 12 | 376.7 → 241.1 | 0.5 → 0.6 | 92.8 → 58.9 | 34.7 → 10.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| idle 1 fresh | 12 | 211.5 → 97.6 | 0.6 → 0.5 | 205.8 → 91.9 | 69.8 → 15.4 | 40.74 → 0.96 | 20.1 → 11.6 | 5.6 → 5.6 | 6/0/0 |
| idle 1 returning | 12 | 208.5 → 97.6 | 0.6 → 0.4 | 202.9 → 91.9 | 69.7 → 15.4 | 40.73 → 0.95 | 20.1 → 11.6 | 5.6 → 5.6 | 6/0/0 |
| idle 2 fresh | 12 | 346.3 → 162.5 | 0.4 → 0.4 | 170.2 → 78.4 | 133.1 → 29.8 | 79.44 → 1.27 | 36.3 → 23.0 | 5.6 → 5.6 | 6/0/0 |
| idle 2 returning | 12 | 340.6 → 162.2 | 0.3 → 0.5 | 167.4 → 78.3 | 133.2 → 29.8 | 79.45 → 1.27 | 36.3 → 23.0 | 5.6 → 5.6 | 6/0/0 |
| idle 4 fresh | 12 | 610.4 → 288.7 | 0.4 → 0.3 | 151.1 → 70.7 | 257.2 → 57.7 | 155.46 → 1.87 | 67.9 → 45.4 | 5.6 → 5.5 | 6/0/0 |
| idle 4 returning | 12 | 598.9 → 288.6 | 0.4 → 0.4 | 148.3 → 70.7 | 257.2 → 57.7 | 155.47 → 1.87 | 67.9 → 45.4 | 5.6 → 5.5 | 6/0/0 |
| native 1 fresh | 12 | 232.4 → 129.9 | 0.6 → 0.5 | 226.8 → 124.3 | 73.7 → 30.3 | 40.71 → 0.96 | 24.2 → 20.7 | 5.6 → 5.6 | 6/0/0 |
| native 1 returning | 12 | 229.6 → 129.9 | 0.6 → 0.5 | 223.9 → 124.2 | 73.8 → 30.2 | 40.72 → 0.96 | 24.2 → 20.6 | 5.6 → 5.6 | 6/0/0 |
| native 2 fresh | 12 | 385.1 → 220.0 | 0.4 → 0.4 | 189.7 → 107.2 | 141.0 → 55.6 | 79.40 → 1.26 | 44.3 → 37.4 | 5.6 → 5.6 | 6/0/0 |
| native 2 returning | 12 | 379.4 → 220.3 | 0.3 → 0.3 | 186.9 → 107.2 | 141.0 → 55.6 | 79.41 → 1.27 | 44.3 → 37.4 | 5.6 → 5.7 | 6/0/0 |
| native 4 fresh | 12 | 684.5 → 396.5 | 0.4 → 0.4 | 169.7 → 97.7 | 272.9 → 104.9 | 155.36 → 1.87 | 83.8 → 70.0 | 5.6 → 5.6 | 6/0/0 |
| native 4 returning | 12 | 673.0 → 396.5 | 0.3 → 0.4 | 166.8 → 97.7 | 272.9 → 104.8 | 155.38 → 1.86 | 83.8 → 70.0 | 5.6 → 5.6 | 6/0/0 |
| chrome 1 fresh | 12 | 751.4 → 637.0 | 2.9 → 3.8 | 745.7 → 631.4 | 85.1 → 41.8 | 40.69 → 0.94 | 35.6 → 32.2 | 5.6 → 5.6 | 6/0/0 |
| chrome 1 returning | 12 | 717.7 → 606.5 | 1.6 → 1.4 | 712.2 → 600.9 | 85.2 → 41.8 | 40.69 → 0.94 | 35.6 → 32.2 | 5.6 → 5.6 | 6/0/0 |
| chrome 2 fresh | 12 | 1,152.6 → 973.2 | 2.8 → 2.1 | 573.1 → 483.9 | 163.4 → 78.3 | 79.30 → 1.24 | 66.8 → 60.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 2 returning | 12 | 1,099.7 → 914.3 | 5.9 → 2.0 | 547.1 → 454.2 | 163.5 → 78.3 | 79.32 → 1.24 | 66.8 → 60.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 4 fresh | 12 | 1,932.1 → 1,602.1 | 3.0 → 6.0 | 478.3 → 396.0 | 317.1 → 149.9 | 155.13 → 1.82 | 128.2 → 115.0 | 5.6 → 5.6 | 6/0/0 |
| chrome 4 returning | 12 | 1,837.0 → 1,517.1 | 14.9 → 10.8 | 459.1 → 377.5 | 317.1 → 149.9 | 155.16 → 1.83 | 128.2 → 114.9 | 5.6 → 5.6 | 6/0/0 |

### Response and shutdown in milliseconds

Each time cell gives p50/p95. A cold result is a decoded frame for bare CLI, an empty window list at idle, or a verified screen change for a native or Chrome edit. Desktops in a pool start sequentially. Warm actions run concurrently, six per connected desktop. Explicit stop excludes disconnect, which is a separate pool time. The last column counts VMs by median cold latency.

| Work, count and profile | Starts per arm | Cold | Cold SD | Warm | Pool disconnect | Stop | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 3,276/6,502 → 781/6,804 | 1,138 → 2,021 | — | — | 247/258 → 144/152 | 5/0/1 |
| bare 1 returning | 12 | 2,952/3,116 → 716/816 | 128 → 81 | — | — | 248/254 → 145/152 | 6/0/0 |
| bare 2 fresh | 24 | 3,266/3,526 → 773/864 | 105 → 84 | — | — | 249/256 → 146/152 | 6/0/0 |
| bare 2 returning | 24 | 2,856/3,114 → 716/810 | 125 → 79 | — | — | 249/256 → 143/151 | 6/0/0 |
| bare 4 fresh | 48 | 3,265/3,526 → 773/866 | 102 → 88 | — | — | 248/256 → 144/153 | 6/0/0 |
| bare 4 returning | 48 | 3,047/3,105 → 717/813 | 123 → 78 | — | — | 247/256 → 145/152 | 6/0/0 |
| idle 1 fresh | 12 | 3,650/3,987 → 776/874 | 145 → 88 | 31/39 → 15/18 | 64.9/76.9 → 2.5/3.0 | 247/257 → 144/149 | 6/0/0 |
| idle 1 returning | 12 | 3,327/3,550 → 718/800 | 177 → 71 | 31/38 → 15/18 | 68.1/76.5 → 2.6/3.1 | 247/256 → 143/153 | 6/0/0 |
| idle 2 fresh | 24 | 3,638/3,959 → 772/863 | 146 → 88 | 40/53 → 20/29 | 129.4/178.7 → 4.9/6.2 | 247/256 → 143/150 | 6/0/0 |
| idle 2 returning | 24 | 3,330/3,543 → 722/806 | 176 → 70 | 40/51 → 20/29 | 128.5/154.4 → 4.7/6.0 | 247/257 → 143/153 | 6/0/0 |
| idle 4 fresh | 48 | 3,636/3,958 → 772/862 | 137 → 83 | 64/90 → 33/50 | 263.2/310.4 → 9.4/11.7 | 247/257 → 145/154 | 6/0/0 |
| idle 4 returning | 48 | 3,324/3,543 → 719/802 | 173 → 72 | 63/88 → 33/51 | 251.5/303.7 → 9.3/13.0 | 248/256 → 143/152 | 6/0/0 |
| native 1 fresh | 12 | 4,310/4,690 → 1,300/1,735 | 166 → 187 | 137/143 → 117/120 | 62.3/77.9 → 3.3/4.0 | 248/255 → 197/202 | 6/0/0 |
| native 1 returning | 12 | 4,097/4,256 → 1,228/1,345 | 189 → 102 | 137/143 → 117/120 | 67.2/75.0 → 3.4/3.9 | 248/255 → 197/203 | 6/0/0 |
| native 2 fresh | 24 | 4,308/4,661 → 1,281/1,405 | 154 → 105 | 145/157 → 122/131 | 129.4/151.9 → 7.0/8.3 | 247/255 → 198/211 | 6/0/0 |
| native 2 returning | 24 | 3,995/4,244 → 1,231/1,353 | 194 → 97 | 145/156 → 122/130 | 128.4/148.5 → 7.4/8.3 | 248/257 → 199/208 | 6/0/0 |
| native 4 fresh | 48 | 4,312/4,659 → 1,286/1,419 | 154 → 105 | 168/193 → 135/155 | 256.9/317.7 → 11.4/15.4 | 248/257 → 196/206 | 6/0/0 |
| native 4 returning | 48 | 3,924/4,248 → 1,232/1,365 | 188 → 99 | 167/192 → 135/154 | 267.1/297.5 → 11.3/14.8 | 247/257 → 196/204 | 6/0/0 |
| chrome 1 fresh | 12 | 5,922/7,678 → 2,041/14,577 | 573 → 4,902 | 137/143 → 117/120 | 71.9/78.7 → 5.3/7.2 | 455/669 → 308/419 | 4/0/2 |
| chrome 1 returning | 12 | 5,480/5,847 → 1,779/2,061 | 279 → 196 | 136/143 → 117/121 | 70.5/81.8 → 5.3/8.8 | 453/465 → 249/316 | 6/0/0 |
| chrome 2 fresh | 24 | 5,796/6,278 → 2,065/2,549 | 242 → 313 | 147/158 → 123/134 | 139.2/163.5 → 12.4/18.2 | 455/664 → 279/315 | 6/0/0 |
| chrome 2 returning | 24 | 5,580/5,850 → 1,786/2,045 | 287 → 203 | 146/158 → 122/133 | 133.9/171.8 → 13.5/19.6 | 454/466 → 250/356 | 6/0/0 |
| chrome 4 fresh | 48 | 5,830/6,319 → 2,235/2,691 | 242 → 334 | 172/207 → 138/160 | 276.0/325.8 → 28.9/39.3 | 455/671 → 251/357 | 6/0/0 |
| chrome 4 returning | 48 | 5,515/5,860 → 1,813/2,043 | 280 → 202 | 171/202 → 137/159 | 278.7/319.0 → 30.7/38.9 | 452/668 → 250/313 | 6/0/0 |

### Text and first screenshot

Each desktop makes one explicit view(0) call after its warm actions. It is the first screenshot for the connected worker. Native and Chrome traces first query the window list and the accessibility tree. Timings are p50/p95 in ms. The last three columns show the median component and whole-pool PSS after the trace in MiB. The idle worker can defer loading image libraries until this call.

| Work, count and profile | Calls each per arm | Windows | Tree | View | Fronts | Workers | Whole |
|---|---:|---:|---:|---:|---:|---:|---:|
| idle 1 fresh | 12 | — | — | 69.4/87.3 → 57.6/64.5 | 40.77 → 1.02 | 30.9 → 19.6 | 222.4 → 105.8 |
| idle 1 returning | 12 | — | — | 67.2/85.8 → 54.3/63.3 | 40.76 → 1.02 | 30.9 → 19.6 | 219.4 → 105.7 |
| idle 2 fresh | 24 | — | — | 68.5/86.5 → 55.3/64.0 | 79.54 → 1.39 | 57.8 → 38.1 | 367.9 → 178.0 |
| idle 2 returning | 24 | — | — | 68.2/85.6 → 55.4/65.4 | 79.54 → 1.39 | 57.8 → 38.1 | 362.2 → 177.7 |
| idle 4 fresh | 48 | — | — | 68.5/85.2 → 55.6/63.7 | 155.67 → 2.12 | 110.6 → 74.4 | 653.4 → 318.4 |
| idle 4 returning | 48 | — | — | 68.5/84.6 → 55.1/64.0 | 155.67 → 2.12 | 110.6 → 74.4 | 641.9 → 318.4 |
| native 1 fresh | 12 | 32.2/38.5 → 16.5/19.3 | 89.1/104.7 → 54.2/63.1 | 65.3/83.2 → 43.6/49.8 | 40.82 → 1.05 | 30.9 → 26.2 | 239.3 → 135.5 |
| native 1 returning | 12 | 33.2/38.5 → 16.4/19.1 | 89.6/107.2 → 53.2/62.3 | 66.4/83.5 → 43.2/50.1 | 40.81 → 1.04 | 30.9 → 26.1 | 236.4 → 135.5 |
| native 2 fresh | 24 | 32.3/39.0 → 16.2/19.4 | 87.9/115.7 → 53.7/62.6 | 66.1/84.4 → 44.1/51.7 | 79.60 → 1.44 | 57.6 → 48.1 | 398.8 → 231.0 |
| native 2 returning | 24 | 32.3/38.6 → 16.3/19.1 | 87.1/103.2 → 53.0/62.6 | 65.9/83.9 → 45.0/51.2 | 79.60 → 1.45 | 57.6 → 48.1 | 393.2 → 231.2 |
| native 4 fresh | 48 | 32.4/39.0 → 16.2/19.7 | 87.5/104.7 → 54.0/64.0 | 66.0/83.9 → 43.9/51.4 | 155.78 → 2.22 | 110.3 → 91.1 | 711.6 → 418.0 |
| native 4 returning | 48 | 32.6/38.8 → 16.2/19.7 | 87.9/105.2 → 53.0/63.7 | 65.5/83.2 → 44.2/51.6 | 155.78 → 2.22 | 110.4 → 91.1 | 700.2 → 417.9 |
| chrome 1 fresh | 12 | 34.6/42.4 → 16.8/19.8 | 115.5/147.9 → 84.9/110.9 | 66.6/84.0 → 44.6/51.8 | 40.91 → 1.06 | 42.3 → 37.7 | 759.2 → 643.4 |
| chrome 1 returning | 12 | 33.9/40.4 → 16.7/20.9 | 116.2/147.3 → 86.8/111.9 | 66.6/86.4 → 44.9/51.6 | 40.92 → 1.07 | 42.3 → 37.7 | 725.8 → 612.9 |
| chrome 2 fresh | 24 | 34.4/40.7 → 16.6/21.3 | 117.4/145.9 → 84.7/114.2 | 68.4/86.1 → 47.3/54.5 | 79.78 → 1.49 | 80.1 → 70.8 | 1,167.4 → 973.3 |
| chrome 2 returning | 24 | 34.1/41.2 → 16.6/20.2 | 116.8/147.5 → 85.7/109.5 | 68.1/84.3 → 46.3/53.1 | 79.80 → 1.49 | 80.1 → 70.8 | 1,115.4 → 927.5 |
| chrome 4 fresh | 48 | 33.8/41.0 → 16.8/20.6 | 118.4/147.4 → 85.3/112.1 | 68.4/86.0 → 46.2/53.8 | 156.12 → 2.32 | 154.8 → 136.1 | 1,948.9 → 1,615.6 |
| chrome 4 returning | 48 | 34.0/42.7 → 16.9/20.1 | 117.1/147.7 → 85.5/111.7 | 68.7/85.4 → 46.4/53.2 | 156.17 → 2.33 | 154.7 → 136.1 | 1,867.2 → 1,541.6 |

### Installed browser and display costs

One simple Chrome page per desktop in the base comparison. Process counts, component PSS in MiB and host counters are pool medians. The host columns measure the whole VM and can include other activity. The host swap change is independent of process SwapPss.

| Work, count and profile | Chrome | Playwright | Display | Processes | Chrome processes | Host PSI some µs | Available MiB | Swap Δ MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| chrome 1 fresh | 403.1 → 404.8 | 122.6 → 109.3 | 121.3 → 68.6 | 39.0 → 38.0 | 16.0 → 16.0 | 0 → 0 | 14,460 → 14,539 | 0 → 0 |
| chrome 1 returning | 372.3 → 374.0 | 123.0 → 109.2 | 118.6 → 68.8 | 35.0 → 34.0 | 12.0 → 12.0 | 0 → 0 | 14,510 → 14,581 | 0 → 0 |
| chrome 2 fresh | 577.4 → 592.1 | 195.9 → 168.7 | 185.6 → 116.9 | 75.0 → 74.0 | 31.0 → 32.0 | 0 → 0 | 14,054 → 14,159 | 0 → 0 |
| chrome 2 returning | 531.7 → 532.7 | 195.7 → 168.9 | 180.2 → 117.2 | 68.0 → 66.0 | 24.0 → 24.0 | 0 → 0 | 14,116 → 14,262 | 0 → 0 |
| chrome 4 fresh | 912.0 → 927.0 | 342.7 → 287.2 | 313.2 → 212.6 | 147.0 → 144.0 | 61.0 → 62.0 | 0 → 0 | 13,197 → 13,471 | 0 → 0 |
| chrome 4 returning | 829.0 → 840.5 | 342.3 → 287.7 | 302.4 → 212.4 | 134.0 → 130.0 | 48.0 → 48.0 | 0 → 0 | 13,336 → 13,617 | 0 → 0 |

### First Chrome use on each comparison VM

The base comparison opens one fresh Chrome desktop after the nonbrowser cases. Each VM has four such fresh starts, one per arm cycle. Only the first uses Chrome before the other arm has launched it. The table keeps its measured latency, user-slice I/O pressure time and major page faults. The last two columns show medians for the remaining fresh starts of each arm on that VM. They illustrate the order effect and have unequal counts. Every first use remains in the comparison above. I/O stalls can overlap other work and cannot be subtracted as a correction.

| VM run | First | Cold ms | Activation ms | I/O some ms | Major faults | Later A ms | Later B ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 49068855630 | A | 7,678 | 2,933 | 1,812 | 2,867 | 5,498 | 1,538 |
| 49068857527 | B | 14,577 | 650 | 10,009 | 2,898 | 6,320 | 2,183 |
| 49068859246 | A | 6,268 | 3,073 | 450 | 2,885 | 5,974 | 2,093 |
| 49068870346 | B | 14,505 | 610 | 9,876 | 2,921 | 5,737 | 1,860 |
| 49068872321 | A | 6,276 | 3,054 | 487 | 2,882 | 5,871 | 1,990 |
| 49068874070 | B | 2,475 | 606 | 571 | 1,570 | 5,732 | 1,883 |

### CPU seconds, peaks and disk

Each value is the pool median. Idle covers eight seconds after a six-second settle. Trace includes the six warm calls, text checks and a screenshot. Whole lifecycle includes start, verification, idle, queue or handoff when applicable, and cleanup. The user slice includes the manager, shared services, browser children and short-lived helpers. Direct CPU is an attribution estimate from observed process and waited-child counters. See the [accounting rules](verification.md#reproduce-the-resource-comparison). Peak is growth of the user-slice high-water mark in MiB. Disk is the net allocation change after stop in MiB.

| Work, count and profile | Start | Idle | Direct idle | Trace | Direct trace | Lifecycle | Peak growth | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 1.56 → 0.93 | 0.005 → 0.003 | 0.001 → 0 | — | — | 1.82 → 1.13 | 93.1 → 70.4 | 0.1 → 0.1 |
| bare 1 returning | 1.11 → 0.84 | 0.005 → 0.003 | 0.001 → 0 | — | — | 1.39 → 1.04 | 93.2 → 69.3 | 0.01 → 0.01 |
| bare 2 fresh | 3.06 → 1.77 | 0.006 → 0.004 | 0.002 → 0 | — | — | 3.62 → 2.17 | 176.4 → 125.2 | 0.3 → 0.3 |
| bare 2 returning | 2.22 → 1.68 | 0.006 → 0.004 | 0.002 → 0 | — | — | 2.77 → 2.08 | 170.1 → 124.4 | 0.02 → 0.02 |
| bare 4 fresh | 6.11 → 3.67 | 0.009 → 0.005 | 0.003 → 0 | — | — | 7.24 → 4.46 | 344.5 → 235.9 | 0.6 → 0.6 |
| bare 4 returning | 4.45 → 3.34 | 0.009 → 0.005 | 0.003 → 0 | — | — | 5.56 → 4.13 | 330.1 → 235.1 | 0.05 → 0.05 |
| idle 1 fresh | 1.91 → 0.89 | 0.005 → 0.003 | 0.001 → 0 | 0.261 → 0.147 | 0.225 → 0.125 | 2.51 → 1.24 | 148.0 → 77.2 | 0.1 → 0.1 |
| idle 1 returning | 1.48 → 0.84 | 0.005 → 0.003 | 0.001 → 0 | 0.262 → 0.147 | 0.226 → 0.131 | 2.10 → 1.19 | 144.3 → 76.5 | 0 → 0 |
| idle 2 fresh | 3.80 → 1.79 | 0.006 → 0.004 | 0.002 → 0 | 0.514 → 0.291 | 0.437 → 0.260 | 5.01 → 2.48 | 297.0 → 150.9 | 0.3 → 0.2 |
| idle 2 returning | 2.99 → 1.69 | 0.006 → 0.004 | 0.002 → 0 | 0.518 → 0.290 | 0.443 → 0.255 | 4.18 → 2.37 | 295.9 → 155.2 | 0 → 0 |
| idle 4 fresh | 7.60 → 3.58 | 0.009 → 0.006 | 0.003 → 0 | 1.038 → 0.581 | 0.900 → 0.518 | 10.02 → 4.98 | 589.6 → 298.8 | 0.5 → 0.5 |
| idle 4 returning | 5.95 → 3.38 | 0.009 → 0.005 | 0.003 → 0 | 1.040 → 0.583 | 0.882 → 0.517 | 8.32 → 4.76 | 583.6 → 303.4 | 0 → 0 |
| native 1 fresh | 2.22 → 1.19 | 0.011 → 0.009 | 0.001 → 0 | 0.445 → 0.236 | 0.364 → 0.189 | 3.53 → 2.15 | 190.2 → 126.5 | 0.1 → 0.1 |
| native 1 returning | 1.80 → 1.14 | 0.011 → 0.009 | 0.001 → 0 | 0.469 → 0.237 | 0.367 → 0.180 | 3.19 → 2.11 | 187.0 → 126.0 | 0.004 → 0.004 |
| native 2 fresh | 4.44 → 2.40 | 0.014 → 0.015 | 0.002 → 0 | 0.865 → 0.466 | 0.698 → 0.362 | 8.02 → 4.66 | 330.1 → 202.8 | 0.3 → 0.2 |
| native 2 returning | 3.61 → 2.30 | 0.014 → 0.014 | 0.002 → 0 | 0.867 → 0.467 | 0.694 → 0.364 | 7.09 → 4.56 | 324.2 → 202.2 | 0 → 0 |
| native 4 fresh | 8.91 → 4.85 | 0.017 → 0.020 | 0.004 → 0 | 1.725 → 0.919 | 1.395 → 0.715 | 12.12 → 6.87 | 652.8 → 401.6 | 0.5 → 0.5 |
| native 4 returning | 7.28 → 4.64 | 0.017 → 0.021 | 0.004 → 0 | 1.747 → 0.926 | 1.412 → 0.726 | 10.52 → 6.68 | 636.7 → 400.4 | 0 → 0 |
| chrome 1 fresh | 3.73 → 2.86 | 0.036 → 0.033 | 0.001 → 0 | 0.550 → 0.319 | 0.402 → 0.211 | 5.78 → 4.59 | 449.5 → 374.2 | 7.2 → 7.2 |
| chrome 1 returning | 3.23 → 2.74 | 0.033 → 0.031 | 0.001 → 0 | 0.543 → 0.317 | 0.396 → 0.203 | 4.44 → 3.57 | 409.8 → 337.0 | 0.1 → 0.1 |
| chrome 2 fresh | 8.29 → 6.53 | 0.080 → 0.066 | 0.002 → 0 | 1.103 → 0.650 | 0.804 → 0.414 | 11.50 → 9.32 | 885.7 → 737.0 | 14.4 → 14.4 |
| chrome 2 returning | 6.51 → 5.49 | 0.056 → 0.057 | 0.002 → 0 | 1.085 → 0.642 | 0.798 → 0.409 | 8.79 → 7.16 | 801.4 → 657.9 | 0.2 → 0.2 |
| chrome 4 fresh | 17.62 → 14.48 | 0.186 → 0.145 | 0.004 → 0 | 2.211 → 1.292 | 1.583 → 0.826 | 23.27 → 18.68 | 1,738.4 → 1,453.3 | 28.8 → 28.8 |
| chrome 4 returning | 13.16 → 11.06 | 0.138 → 0.099 | 0.004 → 0 | 2.176 → 1.271 | 1.581 → 0.826 | 17.68 → 14.13 | 1,587.6 → 1,302.5 | 0.4 → 0.4 |

### Queued admission and human takeover

Queue tests add a third request with two occupied slots. Time includes deliberately retiring one client. The other desktop must retain its verified content. Handoff tests on one native desktop measure the listener, the parked session and the first confirmed response after explicit release. The external viewer is tested separately. Time cells give p50/p95 in ms.

| Profile | Trials each per arm | Queue | Free to ready | Handoff | Release | Parked MiB | Parked CPU s / 8 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| fresh | 12 | 8,252/8,493 → 923/1,039 | 7,855/8,080 → 640/727 | 329/379 → 326/404 | 94/109 → 75/173 | 266.7 → 163.1 | 0.009 → 0.009 |
| returning | 12 | 8,242/8,495 → 927/1,039 | 7,849/8,076 → 641/732 | 330/376 → 324/348 | 97/108 → 77/89 | 263.9 → 163.1 | 0.011 → 0.009 |

### Three-tab Chrome with Playwright

The local catalog requires a receipt, CSV, iframe interaction, saved edits and a rendered canvas. Cold time covers a verified initial download and three usable tabs. Each web trace performs four orders per desktop. Pressure traces use two desktops and 16 orders each. Endurance uses two desktops and 97 orders each over at least 32 minutes. Settled and active are whole PSS before and after the trace. Retained follows 30 seconds of quiet. All memory columns are in MiB.

**pressure** has no complete matched VM. See the failed attempts above.

**budget** has no complete matched VM. See the failed attempts above.

**reclaim** has no complete matched VM. See the failed attempts above.

| Case | Pools per arm | Settled | Active | Active SD | Retained | Active + SwapPss | Slice peak | Active lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 10 | 844.2 → 721.9 | 897.7 → 771.3 | 5.8 → 12.2 | 838.3 → 712.3 | 897.7 → 771.3 | 1,758.0 → 1,669.9 | 5/0/0 |
| 1 returning | 10 | 815.7 → 696.1 | 870.3 → 747.0 | 15.6 → 6.8 | 814.8 → 692.9 | 870.3 → 747.0 | 1,737.7 → 1,657.6 | 5/0/0 |
| 2 fresh | 10 | 1,329.8 → 1,139.9 | 1,420.3 → 1,204.2 | 7.4 → 12.2 | 1,306.0 → 1,102.4 | 1,420.3 → 1,204.2 | 2,334.0 → 2,158.3 | 5/0/0 |
| 2 returning | 10 | 1,285.3 → 1,085.8 | 1,382.2 → 1,168.1 | 8.8 → 9.3 | 1,256.3 → 1,062.4 | 1,382.2 → 1,168.1 | 2,287.0 → 2,113.5 | 5/0/0 |
| 4 fresh | 10 | 2,262.2 → 1,931.8 | 2,421.1 → 2,062.8 | 18.3 → 17.9 | 2,246.2 → 1,871.6 | 2,421.1 → 2,062.8 | 3,422.2 → 3,095.0 | 5/0/0 |
| 4 returning | 10 | 2,180.6 → 1,853.1 | 2,354.1 → 2,012.3 | 21.7 → 18.7 | 2,160.8 → 1,793.1 | 2,354.1 → 2,012.3 | 3,341.0 → 3,044.2 | 5/0/0 |
| endurance | 2 | 1,326.8 → 1,141.0 | 1,380.7 → 1,191.6 | 0.2 → 0.5 | 1,351.2 → 1,162.5 | 1,380.7 → 1,191.6 | 2,139.5 → 1,980.7 | 2/0/0 |

Active components and process counts are pool medians. The display column includes TigerVNC and the main XFCE processes. A fractional count is a median of integer counts. Disk is net allocation after shutdown in MiB.

| Case | OwnDesk | Display | Chrome | Node driver | Processes | Chrome processes | Renderers | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 95.5 → 47.4 | 121.4 → 68.5 | 530.1 → 533.2 | 131.4 → 109.7 | 42.0 → 41.0 | 19.0 → 19.0 | 9.0 → 9.0 | 7.3 → 7.3 |
| 1 returning | 95.7 → 47.8 | 118.6 → 68.5 | 505.9 → 508.2 | 131.0 → 109.5 | 38.0 → 37.0 | 15.0 → 15.0 | 5.0 → 5.0 | 0.1 → 0.2 |
| 2 fresh | 183.8 → 89.6 | 185.7 → 116.7 | 810.8 → 811.0 | 211.0 → 169.3 | 81.0 → 79.0 | 37.0 → 37.0 | 17.0 → 17.0 | 14.5 → 14.5 |
| 2 returning | 183.8 → 89.1 | 180.2 → 117.0 | 779.1 → 775.0 | 210.1 → 169.6 | 74.0 → 72.0 | 30.0 → 30.0 | 10.0 → 10.0 | 0.3 → 0.3 |
| 4 fresh | 358.4 → 175.0 | 313.7 → 212.3 | 1,330.5 → 1,360.5 | 371.4 → 288.3 | 158.0 → 154.0 | 72.0 → 72.0 | 32.0 → 32.0 | 29.1 → 29.0 |
| 4 returning | 358.3 → 171.4 | 302.4 → 212.6 | 1,277.0 → 1,311.4 | 370.5 → 288.5 | 146.0 → 142.0 | 60.0 → 60.0 | 20.0 → 20.0 | 0.7 → 0.6 |
| endurance | 186.9 → 89.5 | 187.7 → 116.9 | 789.6 → 797.8 | 188.4 → 170.6 | 84.0 → 82.0 | 40.0 → 40.0 | 16.0 → 16.0 | 60.7 → 60.7 |

Times are p50/p95 in milliseconds and CPU is median seconds. Individual order timings include the requested operations on one desktop. The controller separately checks saved state and the final rendering. Lifetime CPU includes initialization and shutdown. The endurance interval includes the scheduled gaps.

| Case | Cold | Orders per arm | Order | Order SD | Trace CPU | Direct trace CPU | Lifetime CPU | Stop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 6,113/14,293 → 1,963/13,263 | 40 | 339/468 → 320/466 | 52 → 57 | 1.53 → 1.41 | 0.23 → 0.15 | 7.23 → 6.15 | 492/740 → 348/478 |
| 1 returning | 5,349/6,292 → 1,808/2,519 | 40 | 337/461 → 324/423 | 42 → 40 | 1.57 → 1.44 | 0.23 → 0.15 | 6.04 → 5.21 | 490/742 → 294/435 |
| 2 fresh | 5,754/6,712 → 1,906/3,059 | 80 | 470/577 → 424/537 | 66 → 63 | 3.46 → 2.96 | 0.49 → 0.31 | 14.85 → 12.21 | 496/733 → 341/409 |
| 2 returning | 5,368/6,278 → 1,806/2,484 | 80 | 454/596 → 407/529 | 69 → 62 | 3.21 → 2.82 | 0.47 → 0.31 | 12.35 → 10.22 | 488/733 → 314/412 |
| 4 fresh | 5,751/6,698 → 2,245/3,197 | 160 | 786/1,023 → 760/1,016 | 125 → 132 | 6.75 → 6.29 | 0.92 → 0.63 | 29.97 → 24.57 | 492/740 → 343/437 |
| 4 returning | 5,321/6,275 → 1,838/2,569 | 160 | 777/1,045 → 736/981 | 131 → 125 | 6.80 → 6.17 | 0.93 → 0.61 | 24.25 → 21.62 | 489/734 → 290/420 |
| endurance | 6,176/16,619 → 2,864/5,324 | 388 | 446/484 → 431/476 | 35 → 27 | 82.40 → 78.97 | 8.28 → 4.65 | 95.02 → 89.67 | 618/716 → 384/931 |

### Simultaneous first input

The event count includes every recorded row, even from a failed or partial VM. Timings are p50/p95 for correct inputs on complete series only. The CPU figure is the median for a simultaneous group. Each group must produce one trusted insertion in the intended foreground tab per desktop, with the prior editor untouched. A failed setup can leave planned rows missing.

| Plan | Desktops and profile | A correct | B correct | Timed A / B | A ms | B ms | Series CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| first | 1 alone fresh | 8/8 | 8/8 | 8 / 8 | 5,546/19,469 | 2,139/15,424 | 3.57 → 3.08 |
| first | 1 alone returning | 8/8 | 8/8 | 8 / 8 | 5,173/5,565 | 1,788/2,052 | 2.92 → 2.74 |
| first | 1 editor fresh | 8/8 | 8/8 | 8 / 8 | 5,976/6,484 | 2,332/2,592 | 3.85 → 3.27 |
| first | 1 editor returning | 8/8 | 8/8 | 8 / 8 | 5,646/6,010 | 2,064/2,349 | 3.21 → 3.03 |
| first | 2 alone fresh | 16/16 | 16/16 | 16 / 16 | 6,172/6,802 | 3,270/3,891 | 7.25 → 6.34 |
| first | 2 alone returning | 16/16 | 16/16 | 16 / 16 | 5,627/6,230 | 2,957/3,504 | 6.05 → 5.72 |
| first | 2 editor fresh | 16/16 | 16/16 | 16 / 16 | 6,790/7,498 | 3,704/4,256 | 7.98 → 6.95 |
| first | 2 editor returning | 16/16 | 16/16 | 16 / 16 | 6,226/6,908 | 3,267/3,911 | 6.75 → 6.23 |
| first | 4 alone fresh | 32/32 | 32/32 | 32 / 32 | 9,429/11,282 | 6,599/8,271 | 15.79 → 13.36 |
| first | 4 alone returning | 32/32 | 32/32 | 32 / 32 | 8,279/9,623 | 6,078/7,274 | 13.37 → 12.27 |
| first | 4 editor fresh | 32/32 | 32/32 | 32 / 32 | 10,305/12,775 | 7,307/9,352 | 17.47 → 14.72 |
| first | 4 editor returning | 32/32 | 32/32 | 32 / 32 | 8,839/10,746 | 6,633/8,408 | 14.93 → 13.28 |
| first-pressure | 1 alone fresh | 7/8 | 8/8 | 4 / 4 | 8,829/11,610 | 3,082/3,489 | 3.34 → 2.79 |
| first-pressure | 1 alone returning | 7/7 | 8/8 | 4 / 4 | 5,863/6,006 | 3,408/3,631 | 2.80 → 2.62 |
| first-pressure | 1 editor fresh | 6/6 | 8/8 | 4 / 4 | 6,795/6,855 | 3,634/3,689 | 3.59 → 3.18 |
| first-pressure | 1 editor returning | 6/6 | 8/8 | 4 / 4 | 6,555/6,651 | 3,265/3,589 | 3.14 → 2.80 |
| first-pressure | 2 alone fresh | 12/12 | 16/16 | 8 / 8 | 6,706/7,000 | 3,190/3,387 | 6.12 → 5.45 |
| first-pressure | 2 alone returning | 12/12 | 16/16 | 8 / 8 | 6,988/7,060 | 3,745/3,926 | 5.19 → 4.94 |
| first-pressure | 2 editor fresh | 12/12 | 16/16 | 8 / 8 | 7,323/7,559 | 3,769/3,974 | 6.62 → 5.84 |
| first-pressure | 2 editor returning | 10/10 | 16/16 | 8 / 8 | 7,504/7,637 | 3,871/4,040 | 5.78 → 5.30 |
| first-pressure | 4 alone fresh | 23/24 | 32/32 | 16 / 16 | 8,687/8,851 | 5,969/6,847 | 12.84 → 11.59 |
| first-pressure | 4 alone returning | 24/24 | 32/32 | 16 / 16 | 8,307/8,615 | 5,619/5,873 | 10.58 → 9.73 |
| first-pressure | 4 editor fresh | 20/20 | 32/32 | 16 / 16 | 9,378/9,753 | 6,396/6,720 | 14.19 → 12.03 |
| first-pressure | 4 editor returning | 20/20 | 32/32 | 16 / 16 | 8,752/8,976 | 5,834/6,326 | 11.55 → 10.21 |

### Separate four-desktop diagnostics

Two full minutes after sending the same key to all four displays together. Each arm must return four correct acknowledgments. CPU is in seconds. Final PSS is in MiB. Timer indicates whether the reaper fired during minute two. The diagnostic includes extra instrumentation. No timing samples from this job enter the main comparison.

| Run | Build | Workload | First min | Second min | Total | Direct min 2 | App min 2 | Timer | End PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49068901224 | 7235f46 | native | 0.101 | 0.058 | 0.159 | 0.032 | 0 | 0 | 671.0 |
| 49068901224 | 7235f46 | chrome | 1.977 | 0.926 | 2.903 | 0.031 | 0.713 | 0 | 1,813.6 |
| 49068901224 | e34dc63 | native | 0.068 | 0.025 | 0.093 | 0 | 0 | 0 | 397.3 |
| 49068901224 | e34dc63 | chrome | 0.941 | 1.007 | 1.948 | 0 | 0.704 | 1 | 1,530.1 |
| 49068903240 | e34dc63 | native | 0.062 | 0.018 | 0.080 | 0 | 0 | 0 | 396.7 |
| 49068903240 | e34dc63 | chrome | 0.713 | 1.914 | 2.627 | 0 | 1.693 | 1 | 1,534.2 |
| 49068903240 | 7235f46 | native | 0.082 | 0.159 | 0.241 | 0.028 | 0 | 1 | 671.4 |
| 49068903240 | 7235f46 | chrome | 0.894 | 0.944 | 1.838 | 0.024 | 0.632 | 1 | 1,839.9 |

Five flat and five detailed synthetic RGB images on each returning connection after native and browser use. This measures encoding, delivery and decoding of a known image. Use the View columns above for actual screenshot timings. The earlier rc.1 report used a fresh default connection. Medians of wall time and retained PSS change relative to the start of each class are shown for each class. The last columns cover total allocated MiB in the separate four-profile disk probe after the first and fourth stops.

| Run | Build | Flat ms | Front Δ MiB | Worker Δ MiB | Detailed ms | Front Δ MiB | Worker Δ MiB | Disk 1 | Disk 4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49068901224 | 7235f46 | 51.06 | 0.02 | -0.05 | 337.75 | 39.82 | 4.04 | 28.76 | 29.29 |
| 49068901224 | e34dc63 | 31.13 | 0.05 | -0.05 | 276.26 | 0.13 | -0.003 | 28.75 | 29.28 |
| 49068903240 | e34dc63 | 22.61 | 0.05 | -0.05 | 160.88 | 0.13 | 0 | 28.75 | 29.28 |
| 49068903240 | 7235f46 | 46.99 | 0.04 | -0.05 | 200.40 | 39.81 | 4.04 | 28.75 | 29.29 |

## Previous optimized release

A is `3850c0fb7bb1e76729d669172952ab87383b0400`. B is `e34dc636a937afc60cfca2ed12c47369eeb73c3c`.

The recorded outcomes include failures and partial VMs. Rows are pool samples in compare, trace sessions for the web plans, complete diagnostic arms in profile and individual attempted inputs in first. The matched column counts complete series used for timing, including complete first-input series with missed actions. Missing counts planned rows absent from the log. A rejected measurement or teardown failure can fail CI even with no negative grade in the recorded rows.

| Suite | VMs | CI passed | Matched | A successful / recorded | B successful / recorded | Missing |
|---|---:|---:|---:|---:|---:|---:|
| compare | 6 | 6 | 6 | 288/288 | 288/288 | 0 |
| profile | 2 | 1 | 1 | 1/1 | 1/1 | 2 |
| web | 6 | 6 | 6 | 72/72 | 72/72 | 0 |
| pressure | 4 | 1 | 1 | 2/5 | 3/3 | 8 |
| reclaim | 4 | 4 | 4 | 8/8 | 8/8 | 0 |
| budget | 4 | 4 | 4 | 8/8 | 8/8 | 0 |
| endurance | 2 | 2 | 2 | 2/2 | 2/2 | 0 |
| first | 4 | 4 | 4 | 224/224 | 224/224 | 0 |
| first-pressure | 4 | 0 | 1 | 102/106 | 196/196 | 146 |

### Settled PSS in MiB

Each row gives the whole pool, the sample SD of that total, the typical single desktop excluding shared services, direct OwnDesk processes across the pool, and components. The last column counts VMs where the candidate's median whole PSS was lower, equal or higher. Each VM contributes two samples per arm per row. The CLI-only workload has no MCP processes.

| Work, count and profile | Pools per arm | Whole | SD | One desktop | OwnDesk | Fronts | Workers | Shared | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 91.2 → 85.0 | 0.7 → 0.6 | 85.5 → 79.3 | 8.9 → 2.9 | 0 → 0 | 0 → 0 | 5.7 → 5.6 | 6/0/0 |
| bare 1 returning | 12 | 91.2 → 85.1 | 0.6 → 0.7 | 85.5 → 79.5 | 8.9 → 2.9 | 0 → 0 | 0 → 0 | 5.7 → 5.6 | 6/0/0 |
| bare 2 fresh | 12 | 150.1 → 138.0 | 0.4 → 0.5 | 72.2 → 66.2 | 17.5 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 2 returning | 12 | 149.9 → 137.9 | 0.4 → 0.4 | 72.2 → 66.2 | 17.5 → 5.5 | 0 → 0 | 0 → 0 | 5.6 → 5.6 | 6/0/0 |
| bare 4 fresh | 12 | 265.5 → 241.4 | 0.5 → 0.4 | 64.9 → 58.9 | 34.2 → 10.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| bare 4 returning | 12 | 265.2 → 241.3 | 0.3 → 0.4 | 64.8 → 58.9 | 34.2 → 10.5 | 0 → 0 | 0 → 0 | 5.6 → 5.5 | 6/0/0 |
| idle 1 fresh | 12 | 151.7 → 97.8 | 0.6 → 0.5 | 146.0 → 92.1 | 69.6 → 15.4 | 40.81 → 0.95 | 20.0 → 11.6 | 5.6 → 5.6 | 6/0/0 |
| idle 1 returning | 12 | 151.8 → 97.5 | 0.5 → 0.5 | 146.1 → 91.9 | 69.7 → 15.4 | 40.83 → 0.96 | 20.1 → 11.6 | 5.6 → 5.6 | 6/0/0 |
| idle 2 fresh | 12 | 265.2 → 162.0 | 0.4 → 0.5 | 129.8 → 78.3 | 133.0 → 29.8 | 79.59 → 1.27 | 36.3 → 23.0 | 5.6 → 5.6 | 6/0/0 |
| idle 2 returning | 12 | 265.3 → 162.1 | 0.5 → 0.6 | 129.8 → 78.3 | 132.9 → 29.8 | 79.59 → 1.27 | 36.2 → 23.0 | 5.6 → 5.6 | 6/0/0 |
| idle 4 fresh | 12 | 488.0 → 288.6 | 0.4 → 0.3 | 120.5 → 70.7 | 256.8 → 57.7 | 155.70 → 1.87 | 67.8 → 45.4 | 5.6 → 5.5 | 6/0/0 |
| idle 4 returning | 12 | 487.5 → 288.4 | 0.3 → 0.4 | 120.4 → 70.7 | 256.9 → 57.7 | 155.73 → 1.87 | 67.8 → 45.4 | 5.6 → 5.5 | 6/0/0 |
| native 1 fresh | 12 | 169.2 → 130.1 | 0.5 → 0.6 | 163.5 → 124.5 | 69.6 → 30.2 | 40.78 → 0.95 | 20.1 → 20.6 | 5.6 → 5.7 | 6/0/0 |
| native 1 returning | 12 | 169.0 → 130.0 | 0.4 → 0.6 | 163.4 → 124.3 | 69.6 → 30.2 | 40.78 → 0.95 | 20.1 → 20.6 | 5.6 → 5.7 | 6/0/0 |
| native 2 fresh | 12 | 297.1 → 220.1 | 0.5 → 0.5 | 145.7 → 107.2 | 132.7 → 55.6 | 79.48 → 1.27 | 36.2 → 37.4 | 5.6 → 5.6 | 6/0/0 |
| native 2 returning | 12 | 297.2 → 220.3 | 0.6 → 0.4 | 145.7 → 107.3 | 132.7 → 55.6 | 79.51 → 1.27 | 36.2 → 37.4 | 5.6 → 5.7 | 6/0/0 |
| native 4 fresh | 12 | 547.8 → 396.9 | 0.3 → 0.5 | 135.6 → 97.8 | 256.5 → 104.9 | 155.55 → 1.87 | 67.8 → 70.1 | 5.6 → 5.6 | 6/0/0 |
| native 4 returning | 12 | 547.8 → 396.4 | 0.5 → 0.3 | 135.5 → 97.6 | 256.5 → 104.9 | 155.58 → 1.87 | 67.8 → 70.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 1 fresh | 12 | 677.0 → 637.5 | 3.5 → 3.2 | 671.4 → 631.8 | 81.3 → 41.8 | 40.73 → 0.94 | 31.9 → 32.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 1 returning | 12 | 646.1 → 605.7 | 1.5 → 1.6 | 640.5 → 600.1 | 81.3 → 41.8 | 40.74 → 0.94 | 31.8 → 32.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 2 fresh | 12 | 1,039.4 → 972.4 | 3.2 → 2.1 | 516.6 → 483.2 | 155.9 → 78.3 | 79.40 → 1.24 | 59.4 → 60.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 2 returning | 12 | 993.0 → 915.1 | 10.8 → 5.6 | 493.4 → 454.4 | 155.9 → 78.3 | 79.42 → 1.24 | 59.4 → 60.1 | 5.6 → 5.6 | 6/0/0 |
| chrome 4 fresh | 12 | 1,746.5 → 1,603.2 | 5.1 → 7.9 | 432.6 → 395.3 | 302.2 → 149.9 | 155.33 → 1.83 | 113.6 → 115.0 | 5.6 → 5.6 | 6/0/0 |
| chrome 4 returning | 12 | 1,668.6 → 1,516.3 | 5.5 → 2.8 | 416.1 → 378.0 | 302.2 → 149.9 | 155.35 → 1.83 | 113.6 → 114.9 | 5.6 → 5.6 | 6/0/0 |

### Response and shutdown in milliseconds

Each time cell gives p50/p95. A cold result is a decoded frame for bare CLI, an empty window list at idle, or a verified screen change for a native or Chrome edit. Desktops in a pool start sequentially. Warm actions run concurrently, six per connected desktop. Explicit stop excludes disconnect, which is a separate pool time. The last column counts VMs by median cold latency.

| Work, count and profile | Starts per arm | Cold | Cold SD | Warm | Pool disconnect | Stop | Lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 12 | 841/1,711 → 786/1,575 | 340 → 311 | — | — | 197/206 → 145/154 | 3/0/3 |
| bare 1 returning | 12 | 801/916 → 727/817 | 70 → 80 | — | — | 197/219 → 147/154 | 6/0/0 |
| bare 2 fresh | 24 | 798/895 → 778/875 | 72 → 80 | — | — | 197/203 → 145/151 | 6/0/0 |
| bare 2 returning | 24 | 792/837 → 727/821 | 74 → 78 | — | — | 197/206 → 145/153 | 6/0/0 |
| bare 4 fresh | 48 | 794/897 → 778/875 | 80 → 72 | — | — | 198/207 → 145/153 | 6/0/0 |
| bare 4 returning | 48 | 792/835 → 726/819 | 73 → 73 | — | — | 198/207 → 145/154 | 6/0/0 |
| idle 1 fresh | 12 | 1,211/1,345 → 783/870 | 112 → 88 | 21/26 → 16/19 | 72.4/133.4 → 2.6/3.4 | 198/205 → 144/153 | 6/0/0 |
| idle 1 returning | 12 | 1,167/1,285 → 726/809 | 114 → 79 | 21/26 → 16/19 | 68.7/113.1 → 2.5/3.3 | 198/211 → 143/153 | 6/0/0 |
| idle 2 fresh | 24 | 1,170/1,331 → 776/879 | 126 → 87 | 27/37 → 21/31 | 135.5/168.7 → 5.1/6.4 | 197/202 → 145/151 | 6/0/0 |
| idle 2 returning | 24 | 1,137/1,264 → 725/812 | 126 → 78 | 27/38 → 21/31 | 132.6/172.5 → 4.8/6.2 | 196/209 → 145/154 | 6/0/0 |
| idle 4 fresh | 48 | 1,171/1,398 → 778/869 | 141 → 75 | 45/66 → 35/53 | 266.3/347.4 → 9.8/11.9 | 197/207 → 146/155 | 6/0/0 |
| idle 4 returning | 48 | 1,144/1,306 → 727/811 | 142 → 75 | 45/64 → 34/51 | 260.6/435.9 → 9.8/12.1 | 198/204 → 145/154 | 6/0/0 |
| native 1 fresh | 12 | 1,823/2,024 → 1,291/1,465 | 128 → 120 | 123/127 → 118/121 | 67.9/115.6 → 3.3/4.0 | 196/212 → 196/204 | 6/0/0 |
| native 1 returning | 12 | 1,783/1,935 → 1,243/1,361 | 147 → 102 | 124/127 → 118/121 | 72.2/136.0 → 3.3/4.1 | 197/208 → 197/206 | 6/0/0 |
| native 2 fresh | 24 | 1,812/2,030 → 1,292/1,418 | 158 → 107 | 128/138 → 122/132 | 144.6/186.3 → 8.1/9.2 | 199/211 → 198/209 | 6/0/0 |
| native 2 returning | 24 | 1,795/1,973 → 1,251/1,371 | 160 → 101 | 129/139 → 122/132 | 152.4/172.5 → 8.2/11.1 | 199/209 → 200/214 | 6/0/0 |
| native 4 fresh | 48 | 1,842/2,027 → 1,296/1,436 | 154 → 101 | 148/166 → 138/156 | 259.8/361.9 → 11.7/15.4 | 197/206 → 197/206 | 6/0/0 |
| native 4 returning | 48 | 1,790/1,978 → 1,251/1,373 | 160 → 98 | 148/166 → 137/154 | 259.2/315.9 → 12.1/14.6 | 197/207 → 197/208 | 6/0/0 |
| chrome 1 fresh | 12 | 3,173/3,465 → 2,059/3,063 | 227 → 367 | 124/127 → 118/121 | 79.1/108.3 → 5.7/7.5 | 307/376 → 304/324 | 6/0/0 |
| chrome 1 returning | 12 | 3,022/3,256 → 1,830/2,065 | 189 → 222 | 123/127 → 118/121 | 76.3/95.0 → 5.9/7.0 | 254/319 → 250/318 | 6/0/0 |
| chrome 2 fresh | 24 | 3,134/3,718 → 2,089/2,676 | 319 → 337 | 129/140 → 123/133 | 140.5/178.1 → 13.0/15.5 | 252/319 → 253/319 | 6/0/0 |
| chrome 2 returning | 24 | 3,040/3,281 → 1,864/2,081 | 228 → 209 | 128/140 → 124/134 | 143.1/174.5 → 13.1/16.4 | 248/318 → 250/317 | 6/0/0 |
| chrome 4 fresh | 48 | 3,197/3,743 → 2,258/2,735 | 323 → 349 | 151/172 → 141/166 | 285.0/457.5 → 34.3/56.3 | 252/316 → 305/319 | 6/0/0 |
| chrome 4 returning | 48 | 3,052/3,308 → 1,895/2,079 | 196 → 181 | 150/172 → 139/160 | 283.6/358.3 → 30.7/41.2 | 250/322 → 249/321 | 6/0/0 |

### Text and first screenshot

Each desktop makes one explicit view(0) call after its warm actions. It is the first screenshot for the connected worker. Native and Chrome traces first query the window list and the accessibility tree. Timings are p50/p95 in ms. The last three columns show the median component and whole-pool PSS after the trace in MiB. The idle worker can defer loading image libraries until this call.

| Work, count and profile | Calls each per arm | Windows | Tree | View | Fronts | Workers | Whole |
|---|---:|---:|---:|---:|---:|---:|---:|
| idle 1 fresh | 12 | — | — | 52.3/60.0 → 59.1/69.1 | 40.97 → 1.02 | 25.4 → 19.6 | 157.3 → 105.9 |
| idle 1 returning | 12 | — | — | 48.6/56.0 → 55.2/63.6 | 40.96 → 1.02 | 25.4 → 19.6 | 157.3 → 105.7 |
| idle 2 fresh | 24 | — | — | 47.6/55.6 → 55.6/66.7 | 79.93 → 1.39 | 46.7 → 38.1 | 276.2 → 177.6 |
| idle 2 returning | 24 | — | — | 48.9/57.5 → 56.4/66.7 | 79.88 → 1.39 | 46.6 → 38.1 | 276.2 → 177.7 |
| idle 4 fresh | 48 | — | — | 48.6/56.1 → 56.3/65.4 | 156.40 → 2.12 | 88.3 → 74.4 | 509.8 → 318.5 |
| idle 4 returning | 48 | — | — | 49.8/55.7 → 56.6/65.7 | 156.34 → 2.12 | 88.4 → 74.4 | 509.2 → 318.2 |
| native 1 fresh | 12 | 22.1/25.9 → 17.4/19.7 | 79.3/93.7 → 54.2/65.4 | 49.9/57.3 → 44.2/50.8 | 41.04 → 1.04 | 25.4 → 26.1 | 175.0 → 135.7 |
| native 1 returning | 12 | 22.8/25.2 → 17.1/19.9 | 81.1/91.5 → 54.3/66.1 | 51.9/56.5 → 44.1/50.8 | 41.04 → 1.04 | 25.4 → 26.1 | 174.7 → 135.5 |
| native 2 fresh | 24 | 21.9/26.3 → 16.9/20.0 | 79.1/94.9 → 55.6/66.0 | 50.9/58.3 → 45.7/53.4 | 80.05 → 1.45 | 46.7 → 48.1 | 308.3 → 231.0 |
| native 2 returning | 24 | 22.1/26.3 → 16.8/20.0 | 78.6/95.9 → 54.9/65.2 | 51.1/59.8 → 46.2/53.6 | 80.07 → 1.44 | 46.7 → 48.1 | 308.4 → 231.2 |
| native 4 fresh | 48 | 21.7/26.7 → 16.8/20.4 | 77.6/97.7 → 55.2/65.9 | 49.6/61.8 → 45.9/52.8 | 156.70 → 2.22 | 88.6 → 91.1 | 570.0 → 418.4 |
| native 4 returning | 48 | 21.7/26.4 → 16.6/20.0 | 78.8/93.9 → 55.4/65.6 | 50.5/58.1 → 45.6/52.9 | 156.73 → 2.22 | 88.6 → 91.1 | 570.0 → 417.9 |
| chrome 1 fresh | 12 | 22.8/27.1 → 17.6/21.4 | 109.7/135.6 → 87.5/113.1 | 53.3/59.5 → 46.0/54.6 | 41.13 → 1.07 | 37.0 → 37.6 | 683.7 → 644.0 |
| chrome 1 returning | 12 | 22.0/28.0 → 17.5/21.5 | 107.0/138.5 → 90.0/115.1 | 52.4/60.7 → 46.3/53.6 | 41.14 → 1.07 | 37.0 → 37.6 | 652.7 → 611.7 |
| chrome 2 fresh | 24 | 22.4/27.6 → 17.3/21.6 | 105.5/137.0 → 88.1/113.6 | 55.5/61.7 → 47.6/54.6 | 80.21 → 1.49 | 69.6 → 70.8 | 1,051.9 → 972.8 |
| chrome 2 returning | 24 | 22.1/28.0 → 17.1/22.4 | 107.9/142.5 → 88.2/115.1 | 54.1/62.0 → 47.0/54.6 | 80.23 → 1.49 | 69.5 → 70.8 | 1,005.0 → 926.5 |
| chrome 4 fresh | 48 | 22.7/30.8 → 17.9/22.4 | 106.2/149.5 → 90.7/113.4 | 53.1/66.5 → 49.2/55.4 | 157.00 → 2.33 | 133.6 → 136.2 | 1,766.6 → 1,614.6 |
| chrome 4 returning | 48 | 22.3/28.6 → 17.4/21.3 | 106.5/139.4 → 89.3/115.7 | 53.0/63.8 → 47.7/54.2 | 157.00 → 2.33 | 133.5 → 136.1 | 1,692.4 → 1,539.4 |

### Installed browser and display costs

One simple Chrome page per desktop in the base comparison. Process counts, component PSS in MiB and host counters are pool medians. The host columns measure the whole VM and can include other activity. The host swap change is independent of process SwapPss.

| Work, count and profile | Chrome | Playwright | Display | Processes | Chrome processes | Host PSI some µs | Available MiB | Swap Δ MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| chrome 1 fresh | 405.0 → 404.6 | 109.4 → 109.4 | 68.6 → 68.8 | 38.0 → 38.0 | 16.0 → 16.0 | 0 → 0 | 14,530 → 14,562 | 0 → 0 |
| chrome 1 returning | 373.4 → 373.3 | 109.9 → 109.2 | 68.7 → 68.9 | 34.0 → 34.0 | 12.0 → 12.0 | 0 → 0 | 14,569 → 14,608 | 0 → 0 |
| chrome 2 fresh | 579.0 → 591.2 | 169.4 → 168.5 | 116.9 → 117.0 | 73.0 → 74.0 | 31.0 → 32.0 | 0 → 0.5 | 14,132 → 14,211 | 0 → 0 |
| chrome 2 returning | 532.5 → 534.1 | 170.1 → 168.8 | 116.9 → 117.2 | 66.0 → 66.0 | 24.0 → 24.0 | 1 → 0 | 14,212 → 14,275 | 0 → 0 |
| chrome 4 fresh | 914.8 → 928.5 | 289.8 → 287.8 | 212.5 → 212.5 | 143.0 → 144.0 | 61.0 → 62.0 | 0 → 0 | 13,358 → 13,489 | 0 → 0 |
| chrome 4 returning | 838.5 → 839.7 | 289.3 → 288.3 | 212.7 → 212.7 | 130.0 → 130.0 | 48.0 → 48.0 | 0 → 0 | 13,489 → 13,638 | 0 → 0 |

### First Chrome use on each comparison VM

The base comparison opens one fresh Chrome desktop after the nonbrowser cases. Each VM has four such fresh starts, one per arm cycle. Only the first uses Chrome before the other arm has launched it. The table keeps its measured latency, user-slice I/O pressure time and major page faults. The last two columns show medians for the remaining fresh starts of each arm on that VM. They illustrate the order effect and have unequal counts. Every first use remains in the comparison above. I/O stalls can overlap other work and cannot be subtracted as a correction.

| VM run | First | Cold ms | Activation ms | I/O some ms | Major faults | Later A ms | Later B ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 49068863074 | B | 2,381 | 622 | 465 | 2,881 | 3,006 | 1,909 |
| 49068864748 | A | 3,382 | 634 | 299 | 2,893 | 3,165 | 2,083 |
| 49068866470 | B | 3,063 | 663 | 824 | 2,876 | 3,314 | 2,219 |
| 49068877539 | A | 3,465 | 624 | 414 | 2,878 | 3,293 | 2,059 |
| 49068879326 | B | 2,027 | 471 | 539 | 2,880 | 2,879 | 1,566 |
| 49068881285 | A | 3,181 | 613 | 338 | 1,711 | 2,910 | 1,849 |

### CPU seconds, peaks and disk

Each value is the pool median. Idle covers eight seconds after a six-second settle. Trace includes the six warm calls, text checks and a screenshot. Whole lifecycle includes start, verification, idle, queue or handoff when applicable, and cleanup. The user slice includes the manager, shared services, browser children and short-lived helpers. Direct CPU is an attribution estimate from observed process and waited-child counters. See the [accounting rules](verification.md#reproduce-the-resource-comparison). Peak is growth of the user-slice high-water mark in MiB. Disk is the net allocation change after stop in MiB.

| Work, count and profile | Start | Idle | Direct idle | Trace | Direct trace | Lifecycle | Peak growth | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bare 1 fresh | 1.00 → 0.91 | 0.003 → 0.003 | 0 → 0 | — | — | 1.24 → 1.13 | 75.5 → 69.5 | 0.1 → 0.1 |
| bare 1 returning | 0.92 → 0.86 | 0.003 → 0.003 | 0 → 0 | — | — | 1.16 → 1.06 | 74.9 → 69.4 | 0.01 → 0.01 |
| bare 2 fresh | 1.91 → 1.86 | 0.004 → 0.004 | 0 → 0 | — | — | 2.42 → 2.27 | 136.6 → 125.5 | 0.3 → 0.3 |
| bare 2 returning | 1.82 → 1.74 | 0.004 → 0.004 | 0 → 0 | — | — | 2.30 → 2.16 | 136.0 → 124.5 | 0.02 → 0.02 |
| bare 4 fresh | 3.81 → 3.65 | 0.006 → 0.005 | 0 → 0 | — | — | 4.78 → 4.45 | 258.7 → 235.9 | 0.6 → 0.6 |
| bare 4 returning | 3.61 → 3.48 | 0.005 → 0.006 | 0 → 0 | — | — | 4.60 → 4.28 | 257.4 → 234.9 | 0.05 → 0.05 |
| idle 1 fresh | 1.35 → 0.92 | 0.003 → 0.003 | 0 → 0 | 0.182 → 0.150 | 0.160 → 0.134 | 1.90 → 1.28 | 123.8 → 77.2 | 0.1 → 0.1 |
| idle 1 returning | 1.32 → 0.86 | 0.003 → 0.003 | 0 → 0 | 0.182 → 0.151 | 0.161 → 0.130 | 1.82 → 1.21 | 123.1 → 76.5 | 0 → 0 |
| idle 2 fresh | 2.66 → 1.82 | 0.004 → 0.004 | 0 → 0 | 0.344 → 0.298 | 0.299 → 0.261 | 3.64 → 2.55 | 242.8 → 150.8 | 0.2 → 0.2 |
| idle 2 returning | 2.56 → 1.72 | 0.004 → 0.004 | 0 → 0 | 0.353 → 0.300 | 0.308 → 0.263 | 3.55 → 2.43 | 247.0 → 155.2 | 0 → 0 |
| idle 4 fresh | 5.32 → 3.73 | 0.006 → 0.005 | 0 → 0 | 0.708 → 0.607 | 0.622 → 0.538 | 7.26 → 5.20 | 483.2 → 298.4 | 0.5 → 0.5 |
| idle 4 returning | 5.13 → 3.53 | 0.006 → 0.005 | 0 → 0 | 0.702 → 0.603 | 0.598 → 0.517 | 7.15 → 4.99 | 489.2 → 305.1 | 0 → 0 |
| native 1 fresh | 1.64 → 1.21 | 0.010 → 0.009 | 0 → 0 | 0.320 → 0.247 | 0.256 → 0.194 | 2.80 → 2.20 | 163.8 → 127.7 | 0.1 → 0.1 |
| native 1 returning | 1.56 → 1.17 | 0.010 → 0.009 | 0 → 0 | 0.328 → 0.245 | 0.268 → 0.190 | 2.75 → 2.19 | 163.6 → 126.3 | 0.004 → 0.004 |
| native 2 fresh | 3.25 → 2.49 | 0.015 → 0.014 | 0 → 0 | 0.622 → 0.482 | 0.512 → 0.381 | 5.89 → 4.77 | 276.8 → 202.8 | 0.2 → 0.2 |
| native 2 returning | 3.17 → 2.42 | 0.015 → 0.015 | 0 → 0 | 0.625 → 0.491 | 0.507 → 0.378 | 5.86 → 4.70 | 276.3 → 202.6 | 0 → 0 |
| native 4 fresh | 6.57 → 4.98 | 0.018 → 0.020 | 0 → 0 | 1.225 → 0.965 | 0.984 → 0.744 | 9.21 → 7.10 | 550.1 → 403.9 | 0.5 → 0.5 |
| native 4 returning | 6.40 → 4.85 | 0.018 → 0.021 | 0 → 0 | 1.230 → 0.957 | 1.005 → 0.733 | 9.04 → 6.97 | 549.2 → 401.1 | 0 → 0 |
| chrome 1 fresh | 3.37 → 3.02 | 0.037 → 0.035 | 0 → 0 | 0.422 → 0.338 | 0.305 → 0.216 | 5.44 → 4.78 | 411.2 → 374.9 | 7.2 → 7.2 |
| chrome 1 returning | 3.13 → 2.81 | 0.034 → 0.031 | 0 → 0 | 0.409 → 0.338 | 0.289 → 0.217 | 4.13 → 3.71 | 375.2 → 337.5 | 0.1 → 0.1 |
| chrome 2 fresh | 7.72 → 6.76 | 0.083 → 0.069 | 0 → 0 | 0.803 → 0.678 | 0.575 → 0.432 | 10.61 → 9.58 | 809.9 → 736.8 | 14.4 → 14.4 |
| chrome 2 returning | 6.36 → 5.77 | 0.060 → 0.062 | 0 → 0 | 0.812 → 0.736 | 0.576 → 0.424 | 8.34 → 7.50 | 731.9 → 657.6 | 0.2 → 0.2 |
| chrome 4 fresh | 16.13 → 15.11 | 0.165 → 0.167 | 0 → 0 | 1.626 → 1.406 | 1.162 → 0.874 | 20.89 → 19.73 | 1,601.2 → 1,455.6 | 28.8 → 28.8 |
| chrome 4 returning | 12.63 → 11.87 | 0.099 → 0.115 | 0 → 0 | 1.622 → 1.311 | 1.158 → 0.841 | 16.35 → 15.17 | 1,451.2 → 1,300.7 | 0.4 → 0.4 |

### Queued admission and human takeover

Queue tests add a third request with two occupied slots. Time includes deliberately retiring one client. The other desktop must retain its verified content. Handoff tests on one native desktop measure the listener, the parked session and the first confirmed response after explicit release. The external viewer is tested separately. Time cells give p50/p95 in ms.

| Profile | Trials each per arm | Queue | Free to ready | Handoff | Release | Parked MiB | Parked CPU s / 8 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| fresh | 12 | 998/1,149 → 934/1,058 | 651/756 → 649/741 | 329/374 → 322/381 | 80/102 → 75/86 | 202.4 → 163.3 | 0.009 → 0.009 |
| returning | 12 | 1,010/1,168 → 938/1,059 | 653/759 → 643/742 | 331/369 → 318/363 | 82/103 → 74/85 | 202.2 → 163.1 | 0.010 → 0.009 |

### Three-tab Chrome with Playwright

The local catalog requires a receipt, CSV, iframe interaction, saved edits and a rendered canvas. Cold time covers a verified initial download and three usable tabs. Each web trace performs four orders per desktop. Pressure traces use two desktops and 16 orders each. Endurance uses two desktops and 97 orders each over at least 32 minutes. Settled and active are whole PSS before and after the trace. Retained follows 30 seconds of quiet. All memory columns are in MiB.

| Case | Pools per arm | Settled | Active | Active SD | Retained | Active + SwapPss | Slice peak | Active lower/equal/higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 12 | 770.6 → 722.3 | 818.5 → 770.8 | 9.8 → 13.1 | 759.1 → 711.7 | 818.5 → 770.8 | 1,719.0 → 1,683.0 | 6/0/0 |
| 1 returning | 12 | 743.4 → 696.5 | 790.5 → 746.1 | 7.9 → 7.7 | 736.6 → 692.2 | 790.5 → 746.1 | 1,689.5 → 1,671.4 | 6/0/0 |
| 2 fresh | 12 | 1,222.7 → 1,135.1 | 1,298.3 → 1,202.6 | 9.4 → 13.8 | 1,192.1 → 1,098.1 | 1,298.3 → 1,202.6 | 2,243.1 → 2,167.8 | 6/0/0 |
| 2 returning | 12 | 1,180.1 → 1,085.8 | 1,265.3 → 1,169.0 | 17.6 → 18.0 | 1,158.4 → 1,062.2 | 1,265.3 → 1,169.0 | 2,194.1 → 2,118.8 | 6/0/0 |
| 4 fresh | 12 | 2,093.8 → 1,927.9 | 2,233.3 → 2,057.8 | 24.3 → 10.3 | 2,052.1 → 1,866.1 | 2,233.3 → 2,057.8 | 3,260.6 → 3,106.3 | 6/0/0 |
| 4 returning | 12 | 2,040.6 → 1,852.5 | 2,197.6 → 2,015.5 | 24.2 → 14.3 | 1,985.1 → 1,793.3 | 2,197.6 → 2,015.5 | 3,206.1 → 3,036.4 | 6/0/0 |
| endurance | 2 | 1,212.3 → 1,128.9 | 1,256.1 → 1,184.7 | 0.1 → 4.2 | 1,231.5 → 1,154.7 | 1,256.1 → 1,184.7 | 2,073.0 → 1,984.2 | 2/0/0 |
| pressure | 2 | 805.9 → 707.9 | 910.8 → 870.3 | 45.6 → 68.8 | 807.2 → 784.9 | 1,279.4 → 1,186.1 | 2,043.7 → 1,827.9 | 1/0/0 |
| budget | 8 | 1,066.2 → 1,036.6 | 1,075.2 → 1,068.0 | 9.3 → 20.5 | 1,066.2 → 1,000.3 | 1,075.2 → 1,068.0 | 2,051.7 → 1,972.0 | 4/0/0 |
| reclaim | 8 | 1,075.8 → 988.0 | 1,099.3 → 1,007.5 | 4.7 → 4.7 | 1,076.5 → 999.1 | 1,099.3 → 1,007.5 | 2,046.4 → 1,958.6 | 4/0/0 |

Active components and process counts are pool medians. The display column includes TigerVNC and the main XFCE processes. A fractional count is a median of integer counts. Disk is net allocation after shutdown in MiB.

| Case | OwnDesk | Display | Chrome | Node driver | Processes | Chrome processes | Renderers | Disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 94.7 → 47.6 | 68.4 → 68.5 | 532.6 → 531.7 | 109.7 → 109.5 | 41.0 → 41.0 | 19.0 → 19.0 | 9.0 → 9.0 | 7.3 → 7.3 |
| 1 returning | 94.7 → 47.6 | 68.5 → 68.5 | 506.9 → 507.3 | 109.9 → 109.8 | 37.0 → 37.0 | 15.0 → 15.0 | 5.0 → 5.0 | 0.1 → 0.2 |
| 2 fresh | 182.3 → 89.3 | 116.8 → 116.8 | 817.9 → 809.9 | 169.8 → 169.3 | 79.0 → 79.0 | 37.0 → 37.0 | 17.0 → 17.0 | 14.5 → 14.5 |
| 2 returning | 182.3 → 89.3 | 116.9 → 116.8 | 778.3 → 776.4 | 169.9 → 169.3 | 72.0 → 72.0 | 30.0 → 30.0 | 10.0 → 10.0 | 0.3 → 0.3 |
| 4 fresh | 351.2 → 175.1 | 212.5 → 212.5 | 1,356.4 → 1,356.0 | 289.4 → 288.5 | 154.0 → 154.0 | 72.0 → 72.0 | 32.0 → 32.0 | 29.1 → 29.0 |
| 4 returning | 354.8 → 171.5 | 212.5 → 212.7 | 1,317.8 → 1,313.2 | 289.8 → 288.6 | 142.0 → 142.0 | 60.0 → 60.0 | 20.0 → 20.0 | 0.6 → 0.7 |
| endurance | 174.8 → 89.4 | 116.7 → 116.7 | 776.9 → 790.9 | 170.9 → 170.9 | 82.0 → 82.0 | 40.0 → 40.0 | 16.0 → 16.0 | 60.7 → 60.7 |
| pressure | 142.2 → 63.7 | 41.6 → 44.6 | 614.7 → 651.6 | 103.6 → 101.6 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 14.6 → 14.6 |
| budget | 174.7 → 89.0 | 110.7 → 109.8 | 600.6 → 682.3 | 169.5 → 169.6 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 22.8 → 14.7 |
| reclaim | 182.2 → 89.0 | 110.7 → 111.7 | 625.2 → 621.6 | 169.9 → 169.0 | 78.0 → 78.0 | 36.0 → 36.0 | 16.0 → 16.0 | 22.8 → 18.8 |

Times are p50/p95 in milliseconds and CPU is median seconds. Individual order timings include the requested operations on one desktop. The controller separately checks saved state and the final rendering. Lifetime CPU includes initialization and shutdown. The endurance interval includes the scheduled gaps.

| Case | Cold | Orders per arm | Order | Order SD | Trace CPU | Direct trace CPU | Lifetime CPU | Stop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 fresh | 3,610/15,274 → 2,591/15,579 | 48 | 366/473 → 366/467 | 66 → 69 | 1.72 → 1.69 | 0.19 → 0.19 | 7.94 → 7.47 | 369/476 → 368/580 |
| 1 returning | 3,383/3,592 → 2,199/2,465 | 48 | 365/454 → 362/449 | 42 → 43 | 1.73 → 1.67 | 0.19 → 0.18 | 6.85 → 6.32 | 359/430 → 360/375 |
| 2 fresh | 3,472/3,804 → 2,518/3,105 | 96 | 487/635 → 474/599 | 71 → 65 | 3.60 → 3.58 | 0.39 → 0.37 | 15.93 → 15.15 | 367/423 → 364/435 |
| 2 returning | 3,397/3,595 → 2,331/2,477 | 96 | 490/590 → 485/581 | 65 → 59 | 3.56 → 3.54 | 0.38 → 0.37 | 13.80 → 12.80 | 356/378 → 360/418 |
| 4 fresh | 3,511/3,801 → 2,582/3,171 | 192 | 858/1,103 → 831/1,049 | 138 → 127 | 7.65 → 7.54 | 0.79 → 0.76 | 32.62 → 31.10 | 358/380 → 364/441 |
| 4 returning | 3,484/3,591 → 2,277/2,506 | 192 | 839/1,041 → 825/1,064 | 119 → 120 | 7.46 → 7.50 | 0.78 → 0.76 | 28.32 → 26.36 | 366/408 → 359/383 |
| endurance | 3,742/4,086 → 2,521/3,731 | 388 | 469/542 → 445/532 | 75 → 77 | 79.12 → 77.85 | 5.96 → 4.76 | 90.48 → 88.51 | 384/438 → 384/446 |
| pressure | 3,321/3,644 → 2,073/15,795 | 64 | 405/692 → 389/664 | 77 → 73 | 10.95 → 10.59 | 0.86 → 0.73 | 22.27 → 21.54 | 313/345 → 340/398 |
| budget | 3,947/13,328 → 3,085/13,953 | 256 | 2,354/6,690 → 600/4,245 | 2,081 → 1,193 | 58.91 → 26.37 | 1.26 → 1.04 | 79.85 → 40.67 | 433/743 → 423/546 |
| reclaim | 3,796/13,523 → 3,120/12,446 | 256 | 1,851/5,624 → 1,709/5,631 | 1,743 → 1,907 | 49.14 → 48.40 | 1.18 → 1.09 | 67.79 → 65.41 | 441/748 → 449/712 |

### Memory pressure

MemoryHigh is a reclaim threshold. The 840 MiB case permits swap. The 1,000 MiB case includes the supervisors in the desktop slice. The 920 MiB case excludes them from that slice. Both latter cases set the slice swap limit to zero. Whole PSS still includes those processes. Pressure applies after launch. The table reports medians of the per-trace deltas, sampled swap maximum and available host memory at settle. PSI is pressure stall time. Some and full periods overlap.

| Case and MiB | Swap MiB | High events | Some s | Full s | Major faults | Host some s | Available MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| pressure 840 | 375.3 → 340.8 | 602 → 482 | 0.418 → 0.265 | 0.386 → 0.237 | 39,131 → 42,144 | 0.412 → 0.220 | 13,814 → 13,907 |
| budget 1000 | 0 → 0 | 58,935 → 11,569 | 19.784 → 5.640 | 18.440 → 5.001 | 281,678 → 60,570 | 18.998 → 5.485 | 13,877 → 13,961 |
| reclaim 920 | 0 → 0 | 40,691 → 42,438 | 16.764 → 17.340 | 15.642 → 16.137 | 202,883 → 209,124 | 16.384 → 16.925 | 13,910 → 13,961 |

### Simultaneous first input

The event count includes every recorded row, even from a failed or partial VM. Timings are p50/p95 for correct inputs on complete series only. The CPU figure is the median for a simultaneous group. Each group must produce one trusted insertion in the intended foreground tab per desktop, with the prior editor untouched. A failed setup can leave planned rows missing.

| Plan | Desktops and profile | A correct | B correct | Timed A / B | A ms | B ms | Series CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| first | 1 alone fresh | 8/8 | 8/8 | 8 / 8 | 2,863/7,923 | 2,192/16,542 | 3.29 → 3.40 |
| first | 1 alone returning | 8/8 | 8/8 | 8 / 8 | 2,800/2,811 | 1,949/1,987 | 2.92 → 3.04 |
| first | 1 editor fresh | 8/8 | 8/8 | 8 / 8 | 3,316/3,370 | 2,410/2,509 | 3.62 → 3.68 |
| first | 1 editor returning | 8/8 | 8/8 | 8 / 8 | 3,250/3,265 | 2,234/2,254 | 3.31 → 3.33 |
| first | 2 alone fresh | 16/16 | 16/16 | 16 / 16 | 3,779/3,867 | 3,611/3,834 | 7.06 → 7.02 |
| first | 2 alone returning | 16/16 | 16/16 | 16 / 16 | 3,399/3,777 | 3,258/3,377 | 6.31 → 6.34 |
| first | 2 editor fresh | 16/16 | 16/16 | 16 / 16 | 4,368/4,440 | 3,913/4,169 | 7.80 → 7.59 |
| first | 2 editor returning | 16/16 | 16/16 | 16 / 16 | 3,883/4,248 | 3,568/3,694 | 6.98 → 6.83 |
| first | 4 alone fresh | 32/32 | 32/32 | 32 / 32 | 7,390/7,986 | 7,335/8,115 | 14.92 → 15.87 |
| first | 4 alone returning | 32/32 | 32/32 | 32 / 32 | 6,739/7,142 | 6,768/7,205 | 13.59 → 13.66 |
| first | 4 editor fresh | 32/32 | 32/32 | 32 / 32 | 8,046/8,458 | 7,946/8,405 | 16.20 → 16.25 |
| first | 4 editor returning | 32/32 | 32/32 | 32 / 32 | 7,527/7,818 | 7,228/7,709 | 15.02 → 14.68 |
| first-pressure | 1 alone fresh | 8/8 | 7/7 | 2 / 2 | 2,955/3,247 | 3,592/4,881 | 2.75 → 2.71 |
| first-pressure | 1 alone returning | 8/8 | 7/7 | 2 / 2 | 2,885/2,937 | 2,722/2,845 | 2.54 → 2.54 |
| first-pressure | 1 editor fresh | 3/3 | 7/7 | 2 / 2 | 3,270/3,298 | 2,829/3,041 | 3.15 → 3.02 |
| first-pressure | 1 editor returning | 3/3 | 7/7 | 2 / 2 | 2,976/3,055 | 2,783/2,786 | 2.66 → 2.77 |
| first-pressure | 2 alone fresh | 12/12 | 14/14 | 4 / 4 | 3,484/3,588 | 3,366/3,481 | 5.76 → 5.78 |
| first-pressure | 2 alone returning | 12/12 | 14/14 | 4 / 4 | 3,483/3,902 | 3,176/3,197 | 5.02 → 5.03 |
| first-pressure | 2 editor fresh | 6/6 | 14/14 | 4 / 4 | 4,018/4,207 | 3,703/3,806 | 6.20 → 6.13 |
| first-pressure | 2 editor returning | 6/6 | 14/14 | 4 / 4 | 3,537/3,557 | 3,431/3,621 | 5.31 → 5.49 |
| first-pressure | 4 alone fresh | 18/20 | 28/28 | 7 / 8 | 6,784/6,924 | 6,550/6,964 | 14.19 → 11.92 |
| first-pressure | 4 alone returning | 11/12 | 28/28 | 7 / 8 | 6,369/6,448 | 5,612/5,672 | 11.96 → 10.89 |
| first-pressure | 4 editor fresh | 8/8 | 28/28 | 8 / 8 | 7,869/8,279 | 6,788/7,376 | 15.51 → 13.34 |
| first-pressure | 4 editor returning | 7/8 | 28/28 | 7 / 8 | 6,054/6,241 | 5,704/5,860 | 11.80 → 11.32 |

### Separate four-desktop diagnostics

Two full minutes after sending the same key to all four displays together. Each arm must return four correct acknowledgments. CPU is in seconds. Final PSS is in MiB. Timer indicates whether the reaper fired during minute two. The diagnostic includes extra instrumentation. No timing samples from this job enter the main comparison.

| Run | Build | Workload | First min | Second min | Total | Direct min 2 | App min 2 | Timer | End PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49068907168 | 3850c0f | native | 0.068 | 0.025 | 0.093 | 0 | 0 | 0 | 548.0 |
| 49068907168 | 3850c0f | chrome | 0.972 | 3.135 | 4.106 | 0 | 2.820 | 1 | 1,677.0 |
| 49068907168 | e34dc63 | native | 0.067 | 0.096 | 0.163 | 0 | 0 | 1 | 396.4 |
| 49068907168 | e34dc63 | chrome | 0.947 | 1.715 | 2.662 | 0 | 1.444 | 1 | 1,531.8 |

Five flat and five detailed synthetic RGB images on each returning connection after native and browser use. This measures encoding, delivery and decoding of a known image. Use the View columns above for actual screenshot timings. The earlier rc.1 report used a fresh default connection. Medians of wall time and retained PSS change relative to the start of each class are shown for each class. The last columns cover total allocated MiB in the separate four-profile disk probe after the first and fourth stops.

| Run | Build | Flat ms | Front Δ MiB | Worker Δ MiB | Detailed ms | Front Δ MiB | Worker Δ MiB | Disk 1 | Disk 4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49068907168 | 3850c0f | 27.09 | 0.15 | -0.05 | 233.00 | 8.14 | 0.07 | 28.75 | 29.19 |
| 49068907168 | e34dc63 | 24.01 | 0.05 | -0.05 | 200.91 | 0.13 | 0 | 28.75 | 29.38 |

## Failed and incomplete workflows

Follow a run number to the retained job diagnostics. These contain the last numeric events and source locations only. The row count column gives recorded observations / planned observations. The missing count includes any records lost before writing, even when a job started. In particular the first profile arm may fail before writing its row. The screen timeout is explained in the [release review](round2.md#unresolved-issue-on-four-returning-desktops). Complete first-input series with misses include the corresponding misses. The other incomplete or failed jobs supply no pooled performance estimate.

| Run | Control | Plan | First | Rows | Included | Evidence |
|---|---:|---:|---:|---:|---:|---:|
| [49068934666](evidence/round2/failures/49068934666-web.txt) | main | web | B | 23/24 | no | A trace AssertionError, 8 order times, 42.6 s |
| [49069220740](evidence/round2/failures/49069220740-pressure.txt) | main | pressure | A | 1/4 | no | A teardown AssertionError, 32 order times, 75.2 s, X11 files remained |
| [49069222777](evidence/round2/failures/49069222777-pressure.txt) | main | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 71.7 s, X11 files remained |
| [49069224717](evidence/round2/failures/49069224717-pressure.txt) | main | pressure | A | 1/4 | no | A teardown AssertionError, 32 order times, 77.5 s, X11 files remained |
| [49069226264](evidence/round2/failures/49069226264-pressure.txt) | main | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 69.8 s, X11 files remained |
| [49070397060](evidence/round2/failures/49070397060-reclaim.txt) | main | reclaim | A | 1/4 | no | A trace AssertionError, 0 order times, 125.3 s |
| [49070399067](evidence/round2/failures/49070399067-reclaim.txt) | main | reclaim | B | 2/4 | no | A trace AssertionError, 30 order times, 336.9 s |
| [49070401281](evidence/round2/failures/49070401281-reclaim.txt) | main | reclaim | A | 1/4 | no | A trace AssertionError, 0 order times, 136.0 s |
| [49070403109](evidence/round2/failures/49070403109-reclaim.txt) | main | reclaim | B | 2/4 | no | A trace AssertionError, 0 order times, 127.8 s |
| [49069799450](evidence/round2/failures/49069799450-budget.txt) | main | budget | A | 1/4 | no | A trace AssertionError, 0 order times, 128.2 s |
| [49069801235](evidence/round2/failures/49069801235-budget.txt) | main | budget | B | 2/4 | no | A trace BrokenResourceError, 0 order times, 127.3 s |
| [49069803174](evidence/round2/failures/49069803174-budget.txt) | main | budget | A | 1/4 | no | A trace AssertionError, 0 order times, 128.1 s |
| [49069805458](evidence/round2/failures/49069805458-budget.txt) | main | budget | B | 2/4 | no | A trace AssertionError, 0 order times, 127.1 s |
| [49071275920](evidence/round2/failures/49071275920-first-pressure.txt) | main | first-pressure | B | 59/112 | no | A missing 53, X11 files remained |
| [49071279692](evidence/round2/failures/49071279692-first-pressure.txt) | main | first-pressure | B | 102/112 | no | A missed 2/46, A missing 10, X11 files remained |
| [49068909162](evidence/round2/failures/49068909162-profile.txt) | optimized | profile | B | 0/2 | no | B warm key, no screen acknowledgment after restart |
| [49069444961](evidence/round2/failures/49069444961-pressure.txt) | optimized | pressure | A | 1/4 | no | A teardown AssertionError, 32 order times, 67.4 s, X11 files remained |
| [49069449779](evidence/round2/failures/49069449779-pressure.txt) | optimized | pressure | A | 1/4 | no | A teardown AssertionError, 32 order times, 79.9 s, X11 files remained |
| [49069451856](evidence/round2/failures/49069451856-pressure.txt) | optimized | pressure | B | 2/4 | no | A teardown AssertionError, 32 order times, 63.7 s, X11 files remained |
| [49071283766](evidence/round2/failures/49071283766-first-pressure.txt) | optimized | first-pressure | A | 68/112 | no | A missing 44, X11 files remained |
| [49071285654](evidence/round2/failures/49071285654-first-pressure.txt) | optimized | first-pressure | B | 82/112 | no | A missing 30, X11 files remained |
| [49071287463](evidence/round2/failures/49071287463-first-pressure.txt) | optimized | first-pressure | A | 40/112 | no | A missed 1/12, A missing 44, B missing 28, X11 files remained |
| [49071289343](evidence/round2/failures/49071289343-first-pressure.txt) | optimized | first-pressure | B | 112/112 | yes | A missed 3/56 |

Individual traces from rejected pressure pairs are shown below solely to identify the point of failure. Missing measurements stay blank or use a dash. Last PSS may precede a failure by many seconds. The maximum swap is the largest value actually sampled at checkpoints in the desktop cgroup. SwapPss and whole PSS are separate process measures. A completed trace on a rejected VM contributes no matched speedup.

| Run | Control | Plan | Arm | Round | Order times | Phase | Last PSS MiB | Peak swap sample MiB | Elapsed s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 49069220740 | main | pressure | A | 0 | 32 | teardown | 992.5 | 549.1 | 75.17 |
| 49069222777 | main | pressure | B | 0 | 32 | done | 869.9 | 398.6 | 68.81 |
| 49069222777 | main | pressure | A | 1 | 32 | teardown | 944.3 | 625.6 | 71.74 |
| 49069224717 | main | pressure | A | 0 | 32 | teardown | 994.7 | 511.7 | 77.46 |
| 49069226264 | main | pressure | B | 0 | 32 | done | 915.5 | 419.1 | 63.38 |
| 49069226264 | main | pressure | A | 1 | 32 | teardown | 930.9 | 579.2 | 69.83 |
| 49070397060 | main | reclaim | A | 0 | 0 | trace | — | — | 125.31 |
| 49070399067 | main | reclaim | B | 0 | 32 | done | 1,008.0 | 0 | 81.44 |
| 49070399067 | main | reclaim | A | 1 | 30 | trace | 1,094.1 | 0 | 336.87 |
| 49070401281 | main | reclaim | A | 0 | 0 | trace | — | — | 136.04 |
| 49070403109 | main | reclaim | B | 0 | 32 | done | 1,011.4 | 0 | 81.84 |
| 49070403109 | main | reclaim | A | 1 | 0 | trace | — | — | 127.82 |
| 49069799450 | main | budget | A | 0 | 0 | trace | — | — | 128.22 |
| 49069801235 | main | budget | B | 0 | 32 | done | 1,074.3 | 0 | 68.39 |
| 49069801235 | main | budget | A | 1 | 0 | trace | — | — | 127.31 |
| 49069803174 | main | budget | A | 0 | 0 | trace | — | — | 128.06 |
| 49069805458 | main | budget | B | 0 | 32 | done | 1,038.5 | 0 | 78.27 |
| 49069805458 | main | budget | A | 1 | 0 | trace | — | — | 127.09 |
| 49069444961 | optimized | pressure | A | 0 | 32 | teardown | 996.9 | 418.5 | 67.40 |
| 49069449779 | optimized | pressure | A | 0 | 32 | teardown | 966.7 | 453.2 | 79.90 |
| 49069451856 | optimized | pressure | B | 0 | 32 | done | 885.8 | 400.7 | 69.72 |
| 49069451856 | optimized | pressure | A | 1 | 32 | teardown | 917.4 | 512.4 | 63.74 |

## Runner inventory

Public GitHub-hosted Ubuntu 24.04. Every timed VM assigned the disposable user to two logical CPUs on distinct cores with a two-CPU quota. These virtual machines have more RAM than many laptops. The inventory covers jobs with a recorded runner, including partial ones. The separate instrumented profile artifacts omit this block.

| CPU model | VMs |
|---|---:|
| AMD EPYC 7763 64-Core Processor | 15 |
| AMD EPYC 9V45 96-Core Processor | 9 |
| AMD EPYC 9V74 80-Core Processor | 18 |
| INTEL(R) XEON(R) PLATINUM 8573C | 12 |
| Intel(R) Xeon(R) 6975P-C | 11 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | 3 |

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

Recorded host memory 15,702–15,984 MiB. CPU assignments 0 and 1 on 11 VMs, 0 and 2 on 57 VMs.

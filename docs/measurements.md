# First-round OwnDesk measurements on two cores

See [current release measurements](release-measurements.md) or the first-round [summary and limitations](results.md), [method](verification.md#reproduce-the-resource-comparison) and [paired measurements](evidence/comparison.csv).

## Reading the measurements

Each cell shows original → candidate. Each arm has 20 pool observations for every combination of profile, workload and count. Per-desktop metrics have 20, 40 and 80 observations at 1, 2 and 4 desktops. Each connected desktop performed six warm actions. The two arms have identical counts. A dash means that a workload has no such action.

Fresh uses a new profile. Return uses the same profile after a full stop. CLI has no connected MCP client. MCP idle has a connected front and worker with no app window. GTK has the native test app. Chrome includes the browser, all its children and the Playwright driver.

### Settled memory

Median MiB of proportional set size after at least six seconds of settling and eight seconds of observation. Direct covers the Python front, worker, launcher, session shell and any clipboard holder. Per desktop excludes shared user services. Display covers the six required X and XFCE processes across the pool.

| Desktops | Workload | Profile | Whole | Direct | Per desktop | Shared | Display |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | CLI | Fresh | 151.2 → 91.2 | 9.1 → 8.9 | 145.5 → 85.6 | 5.6 → 5.7 | 122.5 → 69.8 |
| 1 | CLI | Return | 148.0 → 91.0 | 9.1 → 8.9 | 142.4 → 85.4 | 5.6 → 5.7 | 119.4 → 69.6 |
| 2 | CLI | Fresh | 231.1 → 150.2 | 17.8 → 17.5 | 112.7 → 72.3 | 5.6 → 5.6 | 184.3 → 115.4 |
| 2 | CLI | Return | 225.4 → 150.0 | 17.8 → 17.5 | 109.8 → 72.2 | 5.6 → 5.6 | 178.7 → 115.4 |
| 4 | CLI | Fresh | 388.4 → 265.3 | 34.7 → 34.2 | 95.6 → 64.9 | 5.6 → 5.6 | 306.9 → 205.3 |
| 4 | CLI | Return | 376.9 → 265.3 | 34.7 → 34.2 | 92.8 → 64.9 | 5.6 → 5.6 | 295.7 → 205.3 |
| 1 | MCP idle | Fresh | 211.5 → 151.8 | 69.8 → 69.7 | 205.8 → 146.1 | 5.6 → 5.6 | 122.2 → 69.6 |
| 1 | MCP idle | Return | 208.6 → 151.9 | 69.8 → 69.7 | 202.9 → 146.3 | 5.6 → 5.6 | 119.4 → 69.7 |
| 2 | MCP idle | Fresh | 346.3 → 265.4 | 133.2 → 133.0 | 170.3 → 129.9 | 5.6 → 5.6 | 184.2 → 115.3 |
| 2 | MCP idle | Return | 340.6 → 265.6 | 133.1 → 133.0 | 167.5 → 130.0 | 5.6 → 5.6 | 178.6 → 115.5 |
| 4 | MCP idle | Fresh | 610.5 → 487.7 | 257.2 → 256.8 | 151.2 → 120.5 | 5.6 → 5.6 | 306.6 → 205.0 |
| 4 | MCP idle | Return | 599.3 → 487.9 | 257.3 → 256.8 | 148.4 → 120.5 | 5.6 → 5.6 | 295.3 → 205.1 |
| 1 | GTK | Fresh | 232.6 → 169.3 | 73.8 → 69.6 | 226.9 → 163.7 | 5.6 → 5.6 | 120.2 → 67.7 |
| 1 | GTK | Return | 229.7 → 169.2 | 73.8 → 69.6 | 224.0 → 163.5 | 5.6 → 5.6 | 117.4 → 67.8 |
| 2 | GTK | Fresh | 385.2 → 297.3 | 141.0 → 132.8 | 189.8 → 145.9 | 5.6 → 5.6 | 182.4 → 113.9 |
| 2 | GTK | Return | 379.4 → 297.4 | 141.0 → 132.8 | 186.9 → 145.8 | 5.6 → 5.6 | 176.6 → 114.0 |
| 4 | GTK | Fresh | 684.5 → 548.0 | 272.8 → 256.5 | 169.7 → 135.6 | 5.6 → 5.6 | 304.3 → 204.6 |
| 4 | GTK | Return | 673.2 → 547.9 | 272.9 → 256.6 | 166.9 → 135.5 | 5.6 → 5.6 | 293.2 → 204.6 |
| 1 | Chrome | Fresh | 751.7 → 677.0 | 85.2 → 81.4 | 746.1 → 671.4 | 5.6 → 5.6 | 121.4 → 68.6 |
| 1 | Chrome | Return | 719.2 → 646.2 | 85.3 → 81.4 | 713.5 → 640.6 | 5.6 → 5.6 | 118.6 → 68.7 |
| 2 | Chrome | Fresh | 1,152.3 → 1,038.1 | 163.5 → 156.0 | 573.5 → 516.5 | 5.6 → 5.6 | 185.8 → 116.8 |
| 2 | Chrome | Return | 1,099.9 → 991.1 | 163.5 → 156.0 | 546.8 → 493.3 | 5.6 → 5.6 | 180.2 → 117.1 |
| 4 | Chrome | Fresh | 1,930.8 → 1,744.1 | 317.1 → 302.2 | 478.0 → 432.5 | 5.6 → 5.6 | 313.4 → 212.5 |
| 4 | Chrome | Return | 1,839.2 → 1,666.4 | 317.2 → 302.2 | 459.1 → 415.5 | 5.6 → 5.6 | 302.3 → 212.6 |

### Time to a correct result

Milliseconds, p50/p95. Cold includes setup and the first checked result. Warm is a text read on MCP idle or a key to a visible color change. Stop follows client disconnect. All first uses of a new VM are included.

| Desktops | Workload | Profile | Cold | Warm | Stop |
| --- | --- | --- | --- | --- | --- |
| 1 | CLI | Fresh | 3,282/5,862 → 864/5,018 | — | 247/256 → 197/207 |
| 1 | CLI | Return | 2,854/3,122 → 744/834 | — | 248/257 → 196/205 |
| 2 | CLI | Fresh | 3,265/3,534 → 789/888 | — | 247/257 → 195/204 |
| 2 | CLI | Return | 2,855/3,116 → 740/830 | — | 247/257 → 195/203 |
| 4 | CLI | Fresh | 3,269/3,534 → 788/894 | — | 247/256 → 196/206 |
| 4 | CLI | Return | 2,857/3,121 → 737/835 | — | 248/257 → 196/205 |
| 1 | MCP idle | Fresh | 3,629/3,998 → 1,132/1,345 | 30/39 → 20/25 | 247/257 → 195/206 |
| 1 | MCP idle | Return | 3,187/3,581 → 1,076/1,274 | 30/40 → 20/25 | 247/258 → 195/204 |
| 2 | MCP idle | Fresh | 3,613/3,990 → 1,119/1,314 | 38/53 → 25/35 | 246/258 → 195/203 |
| 2 | MCP idle | Return | 3,198/3,573 → 1,080/1,279 | 37/53 → 25/37 | 246/257 → 195/203 |
| 4 | MCP idle | Fresh | 3,616/3,987 → 1,118/1,314 | 62/93 → 41/64 | 248/257 → 195/205 |
| 4 | MCP idle | Return | 3,200/3,582 → 1,123/1,278 | 62/94 → 42/64 | 248/258 → 195/205 |
| 1 | GTK | Fresh | 4,283/4,709 → 1,753/1,998 | 136/144 → 122/127 | 248/259 → 196/204 |
| 1 | GTK | Return | 3,860/4,286 → 1,760/1,911 | 136/144 → 122/126 | 248/257 → 196/205 |
| 2 | GTK | Fresh | 4,276/4,691 → 1,751/1,996 | 143/159 → 127/137 | 247/255 → 198/208 |
| 2 | GTK | Return | 3,858/4,284 → 1,694/1,935 | 142/158 → 127/137 | 247/256 → 197/211 |
| 4 | GTK | Fresh | 4,276/4,702 → 1,763/2,001 | 165/198 → 143/166 | 248/257 → 195/207 |
| 4 | GTK | Return | 3,864/4,290 → 1,730/1,961 | 166/197 → 144/166 | 247/258 → 196/206 |
| 1 | Chrome | Fresh | 5,877/11,458 → 3,086/9,529 | 136/144 → 122/127 | 454/670 → 304/371 |
| 1 | Chrome | Return | 5,324/5,936 → 2,925/3,264 | 136/144 → 122/126 | 450/672 → 247/314 |
| 2 | Chrome | Fresh | 5,768/6,334 → 3,092/3,646 | 143/159 → 128/139 | 453/670 → 249/317 |
| 2 | Chrome | Return | 5,344/5,900 → 2,924/3,262 | 143/159 → 128/139 | 449/667 → 247/316 |
| 4 | Chrome | Fresh | 5,770/6,395 → 3,129/3,665 | 170/205 → 146/173 | 447/671 → 250/321 |
| 4 | Chrome | Return | 5,328/5,933 → 2,952/3,260 | 170/205 → 146/171 | 452/672 → 249/320 |

### CPU time

Median CPU seconds across the entire pool. Idle spans eight seconds. A fixed trace adds final text checks and an explicit full frame per client. The direct columns are estimates using live task clocks and cumulative waited-child ticks. The start column covers the whole pool through the last first interaction.

| Desktops | Workload | Profile | Start | Idle | Direct idle | Trace | Direct trace |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | CLI | Fresh | 1.527 → 0.948 | 0.00451 → 0.00368 | 0.00083 → 0.00000 | — | — |
| 1 | CLI | Return | 1.106 → 0.879 | 0.00466 → 0.00371 | 0.00087 → 0.00000 | — | — |
| 2 | CLI | Fresh | 3.044 → 1.858 | 0.00669 → 0.00399 | 0.00173 → 0.00000 | — | — |
| 2 | CLI | Return | 2.218 → 1.753 | 0.00639 → 0.00397 | 0.00170 → 0.00000 | — | — |
| 4 | CLI | Fresh | 6.150 → 3.690 | 0.00937 → 0.00563 | 0.00333 → 0.00000 | — | — |
| 4 | CLI | Return | 4.474 → 3.498 | 0.00988 → 0.00566 | 0.00328 → 0.00000 | — | — |
| 1 | MCP idle | Fresh | 1.891 → 1.279 | 0.00487 → 0.00334 | 0.00087 → 0.00000 | 0.258 → 0.171 | 0.223 → 0.149 |
| 1 | MCP idle | Return | 1.440 → 1.217 | 0.00507 → 0.00320 | 0.00089 → 0.00000 | 0.257 → 0.168 | 0.214 → 0.149 |
| 2 | MCP idle | Fresh | 3.773 → 2.523 | 0.00654 → 0.00433 | 0.00162 → 0.00000 | 0.515 → 0.337 | 0.436 → 0.293 |
| 2 | MCP idle | Return | 2.933 → 2.434 | 0.00628 → 0.00418 | 0.00166 → 0.00000 | 0.515 → 0.334 | 0.435 → 0.296 |
| 4 | MCP idle | Fresh | 7.584 → 5.028 | 0.00926 → 0.00591 | 0.00320 → 0.00000 | 1.036 → 0.678 | 0.878 → 0.591 |
| 4 | MCP idle | Return | 5.906 → 4.929 | 0.00967 → 0.00605 | 0.00319 → 0.00000 | 1.038 → 0.687 | 0.883 → 0.584 |
| 1 | GTK | Fresh | 2.184 → 1.530 | 0.01128 → 0.00972 | 0.00111 → 0.00000 | 0.437 → 0.304 | 0.351 → 0.250 |
| 1 | GTK | Return | 1.756 → 1.487 | 0.01097 → 0.00965 | 0.00114 → 0.00000 | 0.445 → 0.306 | 0.355 → 0.251 |
| 2 | GTK | Fresh | 4.420 → 3.049 | 0.01571 → 0.01493 | 0.00223 → 0.00000 | 0.863 → 0.605 | 0.690 → 0.482 |
| 2 | GTK | Return | 3.521 → 2.937 | 0.01512 → 0.01502 | 0.00219 → 0.00000 | 0.868 → 0.594 | 0.691 → 0.486 |
| 4 | GTK | Fresh | 8.883 → 6.241 | 0.01731 → 0.01974 | 0.00431 → 0.00000 | 1.715 → 1.192 | 1.376 → 0.972 |
| 4 | GTK | Return | 7.119 → 6.055 | 0.01703 → 0.01936 | 0.00397 → 0.00000 | 1.723 → 1.194 | 1.381 → 0.982 |
| 1 | Chrome | Fresh | 3.639 → 3.035 | 0.03727 → 0.03494 | 0.00104 → 0.00000 | 0.542 → 0.390 | 0.395 → 0.277 |
| 1 | Chrome | Return | 3.058 → 2.826 | 0.03399 → 0.03304 | 0.00106 → 0.00000 | 0.544 → 0.389 | 0.395 → 0.281 |
| 2 | Chrome | Fresh | 8.227 → 6.957 | 0.08257 → 0.08330 | 0.00202 → 0.00000 | 1.072 → 0.770 | 0.784 → 0.561 |
| 2 | Chrome | Return | 6.237 → 5.735 | 0.06031 → 0.05735 | 0.00206 → 0.00000 | 1.093 → 0.772 | 0.789 → 0.560 |
| 4 | Chrome | Fresh | 17.458 → 15.271 | 0.19218 → 0.16162 | 0.00386 → 0.00000 | 2.180 → 1.560 | 1.564 → 1.110 |
| 4 | Chrome | Return | 12.694 → 11.689 | 0.14781 → 0.10514 | 0.00400 → 0.00000 | 2.182 → 1.583 | 1.563 → 1.110 |

### Takeover and queue

A single native desktop was handed off and explicitly released. The two-desktop queue started with both clients attached, then retired one and stopped it. Each figure has 20 observations per arm and profile. Times are p50/p95. The listener was idle. Real viewer behavior has a separate acceptance test.

| Measurement | Fresh | Return |
| --- | --- | --- |
| Start handoff, ms | 327/380 → 327/369 | 321/381 → 319/359 |
| Release to text read, ms | 94/113 → 79/89 | 94/111 → 78/91 |
| With listener, MiB | 266.8 → 202.5 | 264.1 → 202.4 |
| Direct with listener, MiB | 80.4 → 75.0 | 80.3 → 75.0 |
| With listener, idle CPU s | 0.01031 → 0.00945 | 0.01022 → 0.00903 |
| Direct with listener, idle CPU s | 0.00114 → 0.00000 | 0.00108 → 0.00000 |
| Queue to ready, ms | 8,244/8,501 → 985/1,125 | 8,243/8,499 → 992/1,109 |
| Until activation starts, ms | 5,124/5,153 → 335/410 | 5,124/5,151 → 346/394 |
| After slot freed, ms | 7,854/8,076 → 644/754 | 7,849/8,076 → 646/739 |

### Process counts and dispersion

Medians except for SD, the sample standard deviation. Whole PSS and first-result times use different sample counts for multi-desktop pools. Browser processes include the main browser. Shared processes include the user manager.

| Desktops | Workload | Profile | All processes | Direct | Browser | PSS SD, MiB | Cold SD, ms | Trace CPU SD, s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | CLI | Fresh | 18.0 → 17.0 | 2.0 → 2.0 | 0.0 → 0.0 | 0.90 → 0.61 | 982 → 1,696 | — |
| 1 | CLI | Return | 18.0 → 17.0 | 2.0 → 2.0 | 0.0 → 0.0 | 0.62 → 0.51 | 133 → 96 | — |
| 2 | CLI | Fresh | 34.0 → 32.0 | 4.0 → 4.0 | 0.0 → 0.0 | 0.62 → 0.45 | 115 → 90 | — |
| 2 | CLI | Return | 34.0 → 32.0 | 4.0 → 4.0 | 0.0 → 0.0 | 0.45 → 0.40 | 129 → 92 | — |
| 4 | CLI | Fresh | 66.0 → 62.0 | 8.0 → 8.0 | 0.0 → 0.0 | 0.40 → 0.40 | 113 → 87 | — |
| 4 | CLI | Return | 66.0 → 62.0 | 8.0 → 8.0 | 0.0 → 0.0 | 0.41 → 0.54 | 128 → 91 | — |
| 1 | MCP idle | Fresh | 20.0 → 19.0 | 4.0 → 4.0 | 0.0 → 0.0 | 0.68 → 0.55 | 162 → 131 | 0.0396 → 0.0215 |
| 1 | MCP idle | Return | 20.0 → 19.0 | 4.0 → 4.0 | 0.0 → 0.0 | 0.65 → 0.46 | 179 → 132 | 0.0382 → 0.0215 |
| 2 | MCP idle | Fresh | 38.0 → 36.0 | 8.0 → 8.0 | 0.0 → 0.0 | 0.44 → 0.46 | 157 → 131 | 0.0768 → 0.0467 |
| 2 | MCP idle | Return | 38.0 → 36.0 | 8.0 → 8.0 | 0.0 → 0.0 | 0.35 → 0.59 | 176 → 137 | 0.0773 → 0.0475 |
| 4 | MCP idle | Fresh | 74.0 → 70.0 | 16.0 → 16.0 | 0.0 → 0.0 | 0.43 → 0.36 | 152 → 125 | 0.1541 → 0.0947 |
| 4 | MCP idle | Return | 74.0 → 70.0 | 16.0 → 16.0 | 0.0 → 0.0 | 0.38 → 0.44 | 171 → 134 | 0.1506 → 0.0933 |
| 1 | GTK | Fresh | 21.0 → 20.0 | 4.0 → 4.0 | 0.0 → 0.0 | 0.54 → 0.49 | 180 → 148 | 0.0515 → 0.0350 |
| 1 | GTK | Return | 21.0 → 20.0 | 4.0 → 4.0 | 0.0 → 0.0 | 0.69 → 0.42 | 200 → 149 | 0.0522 → 0.0344 |
| 2 | GTK | Fresh | 40.0 → 38.0 | 8.0 → 8.0 | 0.0 → 0.0 | 0.41 → 0.39 | 173 → 149 | 0.1283 → 0.0749 |
| 2 | GTK | Return | 40.0 → 38.0 | 8.0 → 8.0 | 0.0 → 0.0 | 0.38 → 0.38 | 189 → 154 | 0.1065 → 0.0713 |
| 4 | GTK | Fresh | 78.0 → 74.0 | 16.0 → 16.0 | 0.0 → 0.0 | 0.39 → 0.38 | 171 → 146 | 0.2190 → 0.1505 |
| 4 | GTK | Return | 78.0 → 74.0 | 16.0 → 16.0 | 0.0 → 0.0 | 0.42 → 0.53 | 191 → 150 | 0.2200 → 0.1564 |
| 1 | Chrome | Fresh | 39.0 → 38.0 | 4.0 → 4.0 | 16.0 → 16.0 | 3.25 → 3.23 | 2,086 → 2,590 | 0.0641 → 0.0426 |
| 1 | Chrome | Return | 35.0 → 34.0 | 4.0 → 4.0 | 12.0 → 12.0 | 7.20 → 6.95 | 303 → 213 | 0.0623 → 0.0432 |
| 2 | Chrome | Fresh | 75.0 → 73.0 | 8.0 → 8.0 | 31.0 → 31.0 | 2.50 → 3.00 | 272 → 297 | 0.1355 → 0.0931 |
| 2 | Chrome | Return | 68.0 → 66.0 | 8.0 → 8.0 | 24.0 → 24.0 | 12.63 → 11.13 | 285 → 216 | 0.1338 → 0.0937 |
| 4 | Chrome | Fresh | 147.0 → 143.0 | 16.0 → 16.0 | 61.0 → 61.0 | 2.54 → 3.58 | 269 → 319 | 0.2949 → 0.2048 |
| 4 | Chrome | Return | 134.0 → 130.0 | 16.0 → 16.0 | 48.0 → 48.0 | 17.94 → 22.41 | 277 → 216 | 0.2817 → 0.1985 |

### Peaks and storage

Median MiB. Service peak is a per-desktop cgroup high-water mark before teardown. Slice peak includes the controller, both release installations over time and file cache. Growth is relative to the slice immediately before each sample. Disk shows net allocated blocks in measured desktop directories at the end of the trace and after stop. Negative values mean blocks were released.

| Desktops | Workload | Profile | Service peak | Slice peak | Peak growth | Disk running | Disk stopped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | CLI | Fresh | 88.2 → 70.4 | 1,181.8 → 1,164.8 | 93.1 → 75.8 | 0.20 → 0.20 | 0.14 → 0.14 |
| 1 | CLI | Return | 84.8 → 69.3 | 1,183.2 → 1,165.9 | 93.0 → 75.1 | 0.07 → 0.07 | 0.01 → 0.01 |
| 2 | CLI | Fresh | 87.8 → 69.4 | 1,280.8 → 1,242.0 | 176.4 → 137.0 | 0.40 → 0.39 | 0.29 → 0.28 |
| 2 | CLI | Return | 85.0 → 69.3 | 1,274.9 → 1,240.8 | 170.1 → 135.9 | 0.13 → 0.13 | 0.02 → 0.02 |
| 4 | CLI | Fresh | 87.7 → 69.4 | 1,468.0 → 1,385.8 | 342.4 → 258.7 | 0.80 → 0.78 | 0.58 → 0.56 |
| 4 | CLI | Return | 84.9 → 69.4 | 1,456.6 → 1,384.6 | 330.0 → 257.7 | 0.27 → 0.27 | 0.05 → 0.05 |
| 1 | MCP idle | Fresh | 100.0 → 75.9 | 1,242.1 → 1,218.4 | 147.9 → 123.7 | 0.18 → 0.18 | 0.13 → 0.12 |
| 1 | MCP idle | Return | 96.9 → 75.7 | 1,239.1 → 1,219.0 | 144.1 → 123.1 | 0.05 → 0.05 | 0.00 → 0.00 |
| 2 | MCP idle | Fresh | 100.0 → 75.8 | 1,402.2 → 1,348.6 | 296.8 → 242.9 | 0.37 → 0.36 | 0.26 → 0.25 |
| 2 | MCP idle | Return | 96.9 → 75.7 | 1,396.5 → 1,350.1 | 295.5 → 243.1 | 0.11 → 0.11 | 0.00 → 0.00 |
| 4 | MCP idle | Fresh | 99.9 → 75.7 | 1,719.9 → 1,614.3 | 592.0 → 486.1 | 0.73 → 0.72 | 0.52 → 0.50 |
| 4 | MCP idle | Return | 96.9 → 75.6 | 1,709.1 → 1,614.4 | 583.9 → 489.7 | 0.22 → 0.22 | 0.00 → 0.00 |
| 1 | GTK | Fresh | 116.8 → 91.7 | 1,285.5 → 1,259.7 | 191.3 → 163.9 | 0.20 → 0.20 | 0.14 → 0.13 |
| 1 | GTK | Return | 114.2 → 91.4 | 1,283.1 → 1,259.9 | 187.3 → 163.5 | 0.07 → 0.07 | 0.00 → 0.00 |
| 2 | GTK | Fresh | 114.2 → 91.5 | 1,436.3 → 1,383.7 | 335.8 → 274.9 | 0.38 → 0.37 | 0.26 → 0.25 |
| 2 | GTK | Return | 111.1 → 91.4 | 1,431.7 → 1,384.0 | 321.8 → 274.1 | 0.12 → 0.12 | 0.00 → 0.00 |
| 4 | GTK | Fresh | 114.0 → 91.5 | 1,778.2 → 1,675.0 | 652.7 → 549.7 | 0.75 → 0.73 | 0.52 → 0.50 |
| 4 | GTK | Return | 111.1 → 91.4 | 1,766.9 → 1,675.5 | 640.3 → 548.9 | 0.23 → 0.23 | 0.00 → 0.00 |
| 1 | Chrome | Fresh | 401.9 → 364.2 | 1,544.3 → 1,507.0 | 449.1 → 411.8 | 7.67 → 7.67 | 7.20 → 7.20 |
| 1 | Chrome | Return | 363.5 → 327.1 | 1,513.1 → 1,470.0 | 410.6 → 374.4 | 0.56 → 0.60 | 0.07 → 0.12 |
| 2 | Chrome | Fresh | 401.5 → 361.9 | 1,989.5 → 1,908.0 | 878.7 → 799.5 | 15.41 → 15.40 | 14.40 → 14.39 |
| 2 | Chrome | Return | 362.4 → 326.7 | 1,929.4 → 1,846.0 | 801.1 → 731.7 | 1.17 → 1.16 | 0.20 → 0.20 |
| 4 | Chrome | Fresh | 401.8 → 361.7 | 2,871.0 → 2,728.8 | 1,744.0 → 1,601.6 | 30.84 → 30.87 | 28.79 → 28.78 |
| 4 | Chrome | Return | 362.5 → 326.7 | 2,744.9 → 2,582.2 | 1,591.3 → 1,448.2 | 2.32 → 2.36 | 0.39 → 0.43 |

### Hosts and first use

One row per independent VM. The first CLI and first Chrome results on each VM include any first-use delay. These two times are single observations from the release listed first. The complete matched distributions above include them. Each arm was installed twice on each VM. The Linux CPU set used two cores and the user slice quota was 200,000 µs per 100,000 µs.

| Run | Order | CPU | Kernel | RAM, MiB | First CLI, ms | First Chrome, ms |
| --- | --- | --- | --- | --- | --- | --- |
| [48971099251](https://github.com/imraghavojha/owndesk/actions/runs/48971099251) | ABAB | INTEL(R) XEON(R) PLATINUM 8573C | 7.0.0-1020-azure | 15,983 | 4,115 | 11,084 |
| [48971101335](https://github.com/imraghavojha/owndesk/actions/runs/48971101335) | BABA | Intel(R) Xeon(R) 6975P-C | 7.0.0-1018-aws | 15,702 | 6,191 | 9,529 |
| [48972314471](https://github.com/imraghavojha/owndesk/actions/runs/48972314471) | ABAB | AMD EPYC 9V74 80-Core Processor | 7.0.0-1020-azure | 15,984 | 6,317 | 5,971 |
| [48972316739](https://github.com/imraghavojha/owndesk/actions/runs/48972316739) | BABA | AMD EPYC 9V74 80-Core Processor | 7.0.0-1020-azure | 15,984 | 4,607 | 9,019 |
| [48974923704](https://github.com/imraghavojha/owndesk/actions/runs/48974923704) | ABAB | Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | 7.0.0-1020-azure | 15,983 | 5,862 | 6,319 |
| [48974926252](https://github.com/imraghavojha/owndesk/actions/runs/48974926252) | BABA | AMD EPYC 9V74 80-Core Processor | 7.0.0-1020-azure | 15,984 | 3,368 | 3,341 |
| [48976165638](https://github.com/imraghavojha/owndesk/actions/runs/48976165638) | ABAB | AMD EPYC 7763 64-Core Processor | 7.0.0-1020-azure | 15,984 | 5,249 | 11,458 |
| [48976167925](https://github.com/imraghavojha/owndesk/actions/runs/48976167925) | BABA | Intel(R) Xeon(R) 6975P-C | 7.0.0-1018-aws | 15,702 | 5,018 | 9,795 |
| [48978771118](https://github.com/imraghavojha/owndesk/actions/runs/48978771118) | ABAB | Intel(R) Xeon(R) 6975P-C | 7.0.0-1018-aws | 15,702 | 5,122 | 11,962 |
| [48978773495](https://github.com/imraghavojha/owndesk/actions/runs/48978773495) | BABA | AMD EPYC 7763 64-Core Processor | 7.0.0-1020-azure | 15,984 | 2,009 | 8,977 |

Packages observed across runs

| Package | Versions |
| --- | --- |
| google-chrome-stable | 158.0.8127.88-1 |
| libgtk-3-0t64:amd64 | 3.24.41-4ubuntu1.3 |
| libreoffice-calc | 4:24.2.7-0ubuntu0.24.04.7 |
| python3 | 3.12.3-0ubuntu2.1 |
| systemd | 255.4-1ubuntu8.19 |
| tigervnc-standalone-server | 1.13.1+dfsg-2build2 |
| xfce4-session | 4.18.3-1build2 |
| xfwm4 | 4.18.0-1build3 |

### Host memory pressure

Per-sample whole-host pressure stall information (PSI) deltas, changes to swap use and available host memory at the settled snapshot. CPU and memory consumed by the runner can influence these figures. The high-limit counter is per desktop. Its denominator counts desktops.

| Original → candidate | n per arm | Minimum | Median | p95 | Maximum |
| --- | --- | --- | --- | --- | --- |
| Available MiB | 480 | 12,923.36 → 13,061.01 | 14,512.85 → 14,542.65 | 14,836.88 → 14,854.75 | 14,893.84 → 14,913.08 |
| Some tasks stalled, µs | 480 | 0 → 0 | 0 → 0 | 1 → 1 | 9 → 4 |
| All tasks stalled, µs | 480 | 0 → 0 | 0 → 0 | 1 → 1 | 9 → 4 |
| Swap change, MiB | 480 | 0.00 → 0.00 | 0.00 → 0.00 | 0.00 → 0.00 | 0.00 → 0.00 |
| memory.high events | 1120 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |

### Start and shutdown detail

Pool wall time runs from the initial launch through the last checked first result. Activation and stop are per desktop. Activation is measured from systemd timestamps. Disconnect is the combined time to close clients. Zero assigned clients makes the CLI disconnect interval just controller overhead. CPU during teardown of a two-desktop GTK pool includes the queued replacement. Direct CPU before idle includes settling.


### Setup and teardown by condition

Times are p50/p95 in ms. CPU is median seconds per pool.

| Desktops | Workload | Profile | Pool ready | Activation | Disconnect | Direct pre-idle CPU | Teardown CPU |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | CLI | Fresh | 3,282/5,862 → 864/5,019 | 3,068/5,396 → 657/4,802 | 0.01/0.01 → 0.01/0.01 | 0.250 → 0.182 | 0.259 → 0.219 |
| 1 | CLI | Return | 2,854/3,122 → 745/835 | 2,632/2,785 → 582/630 | 0.01/0.01 → 0.01/0.01 | 0.215 → 0.139 | 0.255 → 0.216 |
| 2 | CLI | Fresh | 6,531/7,069 → 1,578/1,775 | 3,054/3,222 → 619/667 | 0.01/0.01 → 0.01/0.01 | 0.487 → 0.357 | 0.514 → 0.432 |
| 2 | CLI | Return | 5,708/6,234 → 1,484/1,659 | 2,634/2,788 → 580/626 | 0.01/0.01 → 0.01/0.01 | 0.431 → 0.277 | 0.513 → 0.435 |
| 4 | CLI | Fresh | 13,080/14,132 → 3,152/3,572 | 3,055/3,227 → 618/679 | 0.01/0.01 → 0.01/0.01 | 0.998 → 0.709 | 1.038 → 0.877 |
| 4 | CLI | Return | 11,441/12,478 → 3,000/3,320 | 2,636/2,790 → 580/633 | 0.01/0.01 → 0.01/0.01 | 0.863 → 0.560 | 1.038 → 0.877 |
| 1 | MCP idle | Fresh | 3,630/3,998 → 1,132/1,346 | 3,058/3,227 → 618/677 | 65.63/84.14 → 66.06/79.08 | 0.786 → 0.640 | 0.315 → 0.281 |
| 1 | MCP idle | Return | 3,188/3,581 → 1,076/1,274 | 2,632/2,794 → 581/627 | 63.55/82.71 → 62.64/76.76 | 0.741 → 0.599 | 0.312 → 0.276 |
| 2 | MCP idle | Fresh | 7,245/7,993 → 2,240/2,620 | 3,052/3,232 → 619/671 | 132.76/166.08 → 126.38/140.36 | 1.562 → 1.275 | 0.640 → 0.553 |
| 2 | MCP idle | Return | 6,397/7,135 → 2,168/2,563 | 2,635/2,788 → 581/632 | 131.30/159.65 → 126.69/157.61 | 1.493 → 1.204 | 0.633 → 0.550 |
| 4 | MCP idle | Fresh | 14,449/15,945 → 4,476/5,246 | 3,053/3,222 → 619/672 | 273.39/317.54 → 266.83/310.98 | 3.159 → 2.552 | 1.286 → 1.110 |
| 4 | MCP idle | Return | 12,909/14,320 → 4,420/5,096 | 2,637/2,794 → 582/632 | 267.73/319.36 → 263.93/316.02 | 2.992 → 2.445 | 1.280 → 1.117 |
| 1 | GTK | Fresh | 4,283/4,709 → 1,753/1,998 | 3,058/3,239 → 620/678 | 64.08/82.90 → 63.64/77.37 | 0.960 → 0.782 | 0.339 → 0.300 |
| 1 | GTK | Return | 3,861/4,287 → 1,760/1,912 | 2,636/2,804 → 584/621 | 66.38/87.81 → 65.85/87.53 | 0.915 → 0.736 | 0.336 → 0.301 |
| 2 | GTK | Fresh | 8,552/9,379 → 3,498/3,983 | 3,060/3,218 → 618/679 | 127.27/159.24 → 126.19/150.10 | 1.913 → 1.533 | 2.622 → 1.831 |
| 2 | GTK | Return | 7,717/8,565 → 3,389/3,866 | 2,632/2,782 → 579/630 | 132.61/156.13 → 127.66/157.66 | 1.826 → 1.455 | 2.542 → 1.827 |
| 4 | GTK | Fresh | 17,126/18,805 → 7,049/7,971 | 3,057/3,231 → 619/682 | 268.58/306.54 → 263.75/332.94 | 3.827 → 3.115 | 1.369 → 1.220 |
| 4 | GTK | Return | 15,444/17,139 → 6,933/7,749 | 2,633/2,789 → 582/626 | 270.56/337.52 → 261.99/307.49 | 3.642 → 2.972 | 1.359 → 1.218 |
| 1 | Chrome | Fresh | 5,877/11,458 → 3,086/9,529 | 3,054/3,227 → 620/669 | 68.72/89.17 → 68.79/84.27 | 0.951 → 0.800 | 0.520 → 0.461 |
| 1 | Chrome | Return | 5,324/5,936 → 2,925/3,264 | 2,633/2,797 → 581/633 | 66.45/85.14 → 66.99/74.86 | 0.902 → 0.755 | 0.477 → 0.421 |
| 2 | Chrome | Fresh | 11,541/12,673 → 6,152/6,988 | 3,055/3,273 → 619/674 | 139.29/176.31 → 134.73/153.11 | 1.932 → 1.596 | 1.013 → 0.901 |
| 2 | Chrome | Return | 10,692/11,805 → 5,862/6,527 | 2,636/2,793 → 581/629 | 138.40/165.43 → 139.93/168.53 | 1.842 → 1.502 | 0.958 → 0.839 |
| 4 | Chrome | Fresh | 23,055/25,516 → 12,556/14,234 | 3,031/3,289 → 620/673 | 286.14/353.01 → 286.37/358.61 | 3.839 → 3.245 | 1.994 → 1.806 |
| 4 | Chrome | Return | 21,307/23,715 → 11,846/12,961 | 2,637/2,799 → 583/633 | 288.61/363.58 → 266.62/340.70 | 3.653 → 3.067 | 1.916 → 1.688 |

### CLI readiness and MCP discovery

Milliseconds, p50/p95 per desktop. CLI ready includes the manager's readiness check and ends before requesting the first screenshot. MCP discovery ends when the new connection lists the Python tool, before starting the desktop. These component timings are included in the first-result clock.

| Desktops | Workload | Profile | CLI ready | MCP discovery |
| --- | --- | --- | --- | --- |
| 1 | CLI | Fresh | 3,175/5,687 → 754/4,863 | — |
| 1 | CLI | Return | 2,752/2,994 → 646/709 | — |
| 2 | CLI | Fresh | 3,166/3,408 → 692/769 | — |
| 2 | CLI | Return | 2,755/2,991 → 643/712 | — |
| 4 | CLI | Fresh | 3,168/3,407 → 692/771 | — |
| 4 | CLI | Return | 2,756/2,996 → 641/712 | — |
| 1 | MCP idle | Fresh | — | 328/441 → 325/432 |
| 1 | MCP idle | Return | — | 313/432 → 318/420 |
| 2 | MCP idle | Fresh | — | 319/429 → 314/412 |
| 2 | MCP idle | Return | — | 318/429 → 316/413 |
| 4 | MCP idle | Fresh | — | 319/428 → 313/418 |
| 4 | MCP idle | Return | — | 321/433 → 319/429 |
| 1 | GTK | Fresh | — | 321/433 → 317/422 |
| 1 | GTK | Return | — | 314/431 → 315/410 |
| 2 | GTK | Fresh | — | 317/430 → 314/427 |
| 2 | GTK | Return | — | 320/432 → 311/421 |
| 4 | GTK | Fresh | — | 320/435 → 317/423 |
| 4 | GTK | Return | — | 321/436 → 315/413 |
| 1 | Chrome | Fresh | — | 318/433 → 314/420 |
| 1 | Chrome | Return | — | 319/445 → 312/428 |
| 2 | Chrome | Fresh | — | 323/428 → 314/420 |
| 2 | Chrome | Return | — | 322/431 → 314/427 |
| 4 | Chrome | Fresh | — | 322/431 → 318/425 |
| 4 | Chrome | Return | — | 321/435 → 319/418 |

### Warm text and screenshot calls

MCP round trips in milliseconds, p50/p95. The sampled UI tree is native AT-SPI on both workloads. Chrome's form value was also read with Playwright.

| Desktops | Workload | Profile | Window list | Accessibility | Full PNG |
| --- | --- | --- | --- | --- | --- |
| 1 | GTK | Fresh | 32.2/39.8 → 21.2/25.5 | 86.2/109.3 → 74.2/93.6 | 64.9/83.6 → 46.3/56.4 |
| 1 | GTK | Return | 32.1/39.6 → 21.3/25.8 | 87.1/108.7 → 74.8/91.7 | 64.8/83.8 → 47.1/55.5 |
| 2 | GTK | Fresh | 31.9/39.2 → 20.8/25.5 | 85.4/107.0 → 72.5/92.3 | 66.3/84.8 → 47.6/57.2 |
| 2 | GTK | Return | 32.2/39.4 → 21.0/25.8 | 87.4/106.7 → 73.9/89.1 | 64.6/83.0 → 45.8/55.6 |
| 4 | GTK | Fresh | 32.4/39.8 → 21.0/25.8 | 86.5/107.3 → 73.6/93.7 | 65.5/83.7 → 47.3/57.3 |
| 4 | GTK | Return | 32.2/39.5 → 21.1/25.9 | 86.4/108.7 → 74.7/91.5 | 65.5/83.8 → 47.5/57.1 |
| 1 | Chrome | Fresh | 33.4/42.4 → 21.4/26.1 | 111.9/149.8 → 102.6/136.8 | 65.8/85.7 → 49.1/59.0 |
| 1 | Chrome | Return | 33.5/42.4 → 21.2/25.8 | 112.5/151.0 → 101.8/133.0 | 64.8/84.9 → 49.2/58.2 |
| 2 | Chrome | Fresh | 33.4/41.8 → 21.5/26.2 | 114.0/148.2 → 99.7/133.2 | 67.3/86.0 → 50.7/60.6 |
| 2 | Chrome | Return | 34.0/42.0 → 21.3/26.9 | 116.4/150.4 → 100.5/136.2 | 69.7/86.3 → 50.2/61.6 |
| 4 | Chrome | Fresh | 33.7/42.4 → 21.3/27.2 | 115.3/150.4 → 101.2/137.1 | 67.5/87.6 → 50.3/61.3 |
| 4 | Chrome | Return | 33.5/42.7 → 21.5/27.0 | 114.7/153.0 → 102.2/136.3 | 66.6/85.7 → 50.8/61.7 |

### Largest contributors on a fresh desktop

The eight largest settled components on either release, ranked by candidate median PSS. One desktop per pool. Sample counts match the other per-pool figures. The CPU column measures only threads still visible at the end of the six-action trace. Waited helper processes and work by threads that exited during the trace can be substantial. Use the whole-pool CPU figures above for comparisons. Dispatches count scheduling events during the eight idle seconds. PSS shares change when other processes stop mapping a library. The columns are separate medians.

| Workload | Component | PSS, MiB | Trace live CPU, ms | Idle dispatches |
| --- | --- | --- | --- | --- |
| MCP idle | front | 40.74 → 40.82 | 16.66 → 16.22 | 0.0 → 0.0 |
| MCP idle | worker | 20.13 → 20.06 | 41.75 → 27.18 | 0.0 → 0.0 |
| MCP idle | Xtigervnc | 25.01 → 19.65 | 3.77 → 2.31 | 0.0 → 0.0 |
| MCP idle | xfdesktop | 13.14 → 13.50 | 0.00 → 0.00 | 0.0 → 0.0 |
| MCP idle | xfce4-panel | 10.47 → 10.82 | 0.00 → 0.00 | 2.0 → 2.0 |
| MCP idle | xfwm4 | 10.85 → 10.34 | 0.00 → 0.00 | 0.0 → 0.0 |
| MCP idle | xfsettingsd | 8.05 → 8.37 | 0.08 → 0.07 | 0.0 → 0.0 |
| MCP idle | launcher | 7.79 → 7.64 | 0.00 → 0.00 | 16.0 → 0.0 |
| MCP idle | xfce4-session | 54.67 → 6.92 | 0.00 → 0.00 | 6.0 → 4.0 |
| GTK | front | 40.73 → 40.78 | 23.78 → 23.91 | 0.0 → 0.0 |
| GTK | Xtigervnc | 25.01 → 20.19 | 20.99 → 12.97 | 9.0 → 9.0 |
| GTK | worker | 24.20 → 20.07 | 68.45 → 35.38 | 0.0 → 0.0 |
| GTK | native | 19.32 → 19.55 | 11.16 → 11.20 | 10.0 → 10.0 |
| GTK | xfdesktop | 12.93 → 13.19 | 0.52 → 0.50 | 0.0 → 0.0 |
| GTK | xfce4-panel | 9.72 → 9.99 | 1.02 → 0.98 | 2.0 → 2.0 |
| GTK | xfwm4 | 10.29 → 9.70 | 1.26 → 1.23 | 9.0 → 9.0 |
| GTK | xfsettingsd | 7.77 → 8.02 | 1.11 → 1.06 | 0.0 → 0.0 |
| GTK | xfce4-session | 54.48 → 6.64 | 0.84 → 0.86 | 6.0 → 4.0 |
| Chrome | chrome | 403.31 → 404.84 | 68.18 → 66.80 | 433.0 → 433.0 |
| Chrome | playwright | 122.75 → 109.61 | 2.15 → 2.21 | 0.0 → 0.0 |
| Chrome | front | 40.70 → 40.75 | 26.27 → 26.27 | 0.0 → 0.0 |
| Chrome | worker | 35.61 → 31.87 | 73.68 → 41.43 | 0.0 → 0.0 |
| Chrome | Xtigervnc | 27.03 → 21.95 | 20.34 → 8.65 | 14.0 → 14.0 |
| Chrome | xfdesktop | 12.67 → 12.94 | 0.79 → 0.80 | 1.0 → 1.0 |
| Chrome | xfce4-panel | 9.76 → 9.94 | 1.40 → 1.46 | 3.0 → 3.0 |
| Chrome | xfwm4 | 10.05 → 9.42 | 1.01 → 1.01 | 1.0 → 1.0 |
| Chrome | xfce4-session | 54.24 → 6.47 | 0.84 → 0.85 | 1.0 → 1.0 |

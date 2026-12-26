# Numerical appendix

[Report](../REPORT.md) · [Protocol](../PROTOCOL.md) · [Reproduction](../README.md)

Read paired numbers as nearest-rank p50 / p95. Input and completion columns condition on the endpoint being reached. The two “All” columns rank an unreached endpoint after every observed time. A dash means the percentile was never reached. Counts in “Inputs” and “Correct” use the same submitted denominator. Both rates charge failed time. Turnover adds stop time. Each VM contributes 6, 12 and 24 primary jobs at widths 1, 2 and 4 respectively. The overall rate uses total correct divided by total batch wall time.

CPU is the whole account's core seconds. Active cores divide that by elapsed seconds. Idle uses thousandths of one core over eight seconds. Primary PSS is the account sum excluding the replay process at the end of each concurrent batch. Accounts retain their normal service overhead. The queue sampler instead starts at the first finishing job, before its teardown. Memory is a distribution over snapshots. A job can have a verified first effect and fail later. The 'tools' form, enrollment, queue, idle and admission rows are supplementary. A failed enrollment contributes one failed visit, regardless of any saved cookie. The paired intervals resample entire VMs 5,000 times. They describe sensitivity to these few VMs and failures.

[Matched Alt+Tab tickets](focus-pairs.csv) show the original and final outcomes, including both controls. Each row joins the same seed, width, job number, ticket, arm order and arm across different VMs. A true "hold" flag means the second editor was active when the probe ran. The driver samples this flag only on failure. A successful Unicode replay requires both switches, the exact saved document and the untouched second document. The driver uses Alt+Tab twice. It does not exercise the reverse shortcut.

The “Common jobs” CSV conditions each latency comparison on both arms reaching that endpoint on the identical job. Its percentage is the median of per-job changes relative to the reference. This selection never changes the score or the throughput denominator. “Batch history” preserves execution order, terminal process counts, CPU and time for each measured group. The stock review and restart traces are [reported separately](../SUPPLEMENT.md).

## Original two-arm comparison

[Actions run 51904649021](https://github.com/imraghavojha/owndesk/actions/runs/51904649021) · [Hosts](51904649021/hosts.csv) · [Per VM](51904649021/per-vm.csv) · [All endpoints](51904649021/summary.csv) · [Effects](51904649021/effects.csv) · [Failures](51904649021/failures.csv) · [Batch history](51904649021/inventory.csv) · [Tool stages](51904649021/calls.csv) · [Common jobs](51904649021/common.csv)

### Cold primary jobs

| Desks | Arm | Inputs | Correct | Input s | Done s | All input s | All done s | Correct/h | Turnover/h |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 48 | 48/48 | 1.41 / 1.92 | 1.88 / 2.58 | 1.41 / 1.92 | 1.88 / 2.58 | 1,801 | 1,614 |
| 1 | T3OS | 45 | 44/48 | 0.67 / 1.11 | 0.78 / 2.05 | 0.67 / — | 0.81 / — | 1,994 | 1,604 |
| 2 | OwnDesk | 96 | 96/96 | 1.83 / 2.72 | 2.33 / 3.29 | 1.83 / 2.72 | 2.33 / 3.29 | 2,969 | 2,602 |
| 2 | T3OS | 89 | 89/96 | 1.05 / 1.37 | 1.22 / 2.08 | 1.06 / — | 1.25 / — | 3,554 | 2,523 |
| 4 | OwnDesk | 192 | 192/192 | 3.34 / 5.39 | 3.83 / 6.35 | 3.34 / 5.39 | 3.83 / 6.35 | 3,273 | 2,858 |
| 4 | T3OS | 184 | 180/192 | 1.71 / 2.86 | 2.36 / 3.78 | 1.73 / 3.02 | 2.44 / — | 3,781 | 3,410 |
| all | OwnDesk | 336 | 336/336 | 2.42 / 5.14 | 3.04 / 6.06 | 2.42 / 5.14 | 3.04 / 6.06 | 2,856 | 2,511 |
| all | T3OS | 318 | 313/336 | 1.09 / 2.73 | 1.38 / 3.59 | 1.13 / — | 1.55 / — | 3,304 | 2,710 |

| Desks | Arm | Wall s | CPU s | CPU s/correct | Active cores | PSS MiB | Private screen s | Stop s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 95.9 | 80.5 | 1.68 | 0.84 | 155 / 563 | 0.59 / 0.78 | 0.24 / 0.31 |
| 1 | T3OS | 79.4 | 49.8 | 1.13 | 0.63 | 203 / 648 | 0.17 / 0.18 | 0.10 / 5.08 |
| 2 | OwnDesk | 116.4 | 165.9 | 1.73 | 1.43 | 266 / 826 | 0.81 / 1.05 | 0.32 / 0.47 |
| 2 | T3OS | 90.2 | 105.4 | 1.18 | 1.17 | 284 / 914 | 0.18 / 0.20 | 0.15 / 5.16 |
| 4 | OwnDesk | 211.2 | 358.4 | 1.87 | 1.70 | 482 / 1,349 | 1.61 / 2.34 | 0.59 / 1.00 |
| 4 | T3OS | 171.4 | 226.1 | 1.26 | 1.32 | 445 / 1,435 | 0.24 / 0.27 | 0.25 / 0.55 |
| all | OwnDesk | 423.6 | 604.9 | 1.80 | 1.43 | 482 / 1,335 | 1.41 / 2.28 | 0.33 / 0.78 |
| all | T3OS | 341.0 | 381.4 | 1.22 | 1.12 | 445 / 1,381 | 0.21 / 0.27 | 0.15 / 5.11 |

### Task outcomes by type

| Task | Arm | Inputs | Correct | Input s | Done s | Correct/h | Turnover/h |
| --- | --- | --- | --- | --- | --- | --- | --- |
| native | OwnDesk | 56 | 56/56 | 2.16 / 3.06 | 2.58 / 3.48 | 3,874 | 3,377 |
| native | T3OS | 56 | 56/56 | 0.77 / 0.99 | 0.85 / 1.09 | 11,940 | 10,374 |
| form | OwnDesk | 56 | 56/56 | 3.42 / 11.72 | 4.34 / 12.47 | 2,055 | 1,855 |
| form | T3OS | 51 | 50/56 | 1.92 / 2.88 | 2.25 / 3.11 | 2,469 | 1,744 |
| mixed | OwnDesk | 56 | 56/56 | 3.49 / 5.71 | 4.35 / 6.50 | 2,493 | 2,145 |
| mixed | T3OS | 51 | 51/56 | 1.73 / 3.00 | 2.45 / 3.66 | 2,811 | 2,123 |
| unicode | OwnDesk | 56 | 56/56 | 2.75 / 4.20 | 3.41 / 4.88 | 2,853 | 2,506 |
| unicode | T3OS | 54 | 52/56 | 1.60 / 1.98 | 3.23 / 4.69 | 1,770 | 1,716 |
| recovery | OwnDesk | 56 | 56/56 | 2.08 / 3.14 | 2.83 / 3.97 | 3,446 | 3,048 |
| recovery | T3OS | 56 | 54/56 | 0.72 / 0.94 | 1.05 / 1.41 | 5,804 | 5,374 |
| visit | OwnDesk | 56 | 56/56 | 3.08 / 4.66 | 3.37 / 4.87 | 3,182 | 2,771 |
| visit | T3OS | 50 | 50/56 | 1.66 / 2.72 | 1.89 / 2.86 | 3,857 | 2,931 |
| tools | OwnDesk | 56 | 56/56 | 4.72 / 6.67 | 5.19 / 7.25 | 2,157 | 1,934 |
| tools | T3OS | 50 | 50/56 | 1.97 / 10.04 | 2.22 / 10.24 | 2,167 | 1,663 |

| Arm | Phase | All recorded errors |
| --- | --- | --- |
| T3OS | form | 1 × `download`, 5 × `input-form` |
| T3OS | mixed | 5 × `copy` |
| T3OS | unicode | 4 × `focus:editor` |
| T3OS | recovery | 2 × `saved-note` |
| T3OS | visit | 4 × `enrollment-failed`, 2 × `input-identify` |
| T3OS | return | 4 × `input-start` |
| T3OS | tools | 6 × `input-form` |

### Enrollment and second transaction

[Full-cycle rates](51904649021/visit-cycle.csv) charge both submissions and both teardowns to the confirmed second order. Remembered counts include attempts that reached the return page and may still have failed.

| Arm | Enrolled | Return page reached | Remembered | Confirmed | Both stops included /h |
| --- | --- | --- | --- | --- | --- |
| OwnDesk | 56/56 | 56 | 56 | 56 | 1,278 |
| T3OS | 52/56 | 52 | 0 | 50 | 1,126 |

### Common FIFO queue and separate admission probe

| Slots | Arm | Correct | Admit s | Input s | Done s | Correct/h | CPU s/correct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 24/24 | 1.72 / 7.74 | 2.87 / 8.74 | 3.29 / 9.17 | 1,805 | 1.33 |
| 1 | T3OS | 24/24 | 0.58 / 1.21 | 0.99 / 1.63 | 1.07 / 1.71 | 6,262 | 0.45 |
| 2 | OwnDesk | 48/48 | 2.11 / 4.50 | 3.40 / 6.00 | 3.82 / 6.42 | 3,450 | 1.33 |
| 2 | T3OS | 48/48 | 0.64 / 1.82 | 1.14 / 2.23 | 1.23 / 2.31 | 9,504 | 0.48 |
| 4 | OwnDesk | 96/96 | 3.21 / 7.61 | 5.51 / 10.43 | 5.95 / 10.89 | 4,374 | 1.42 |
| 4 | T3OS | 96/96 | 1.10 / 3.89 | 2.02 / 4.70 | 2.12 / 4.80 | 11,716 | 0.49 |
| all | OwnDesk | 168/168 | 2.91 / 7.34 | 4.76 / 9.43 | 5.18 / 9.87 | 3,418 | 1.38 |
| all | T3OS | 168/168 | 0.99 / 2.62 | 1.63 / 3.61 | 1.71 / 3.72 | 9,838 | 0.48 |

[Product admission](51904649021/admission.csv) holds two active clients and starts releasing one after a second. The third client must save its own file and the survivor must remain usable.

| Arm | Probe passed | Queued | Saved before release | Third save s |
| --- | --- | --- | --- | --- |
| OwnDesk | 8/8 | 8 | 0 | 2.27 / 2.60 |
| T3OS | 8/8 | N/A | 8 | 0.42 / 0.47 |

### Idle after connection and form attempts

Bare and form columns include all measured intervals. The last three columns restrict form holds to VMs where every arm completed every download at that width. Values in those last two columns are medians.

| Desks | Arm | Bare MiB | Bare mCPU | Form MiB | Form mCPU | Matched VMs | Matched MiB | Matched mCPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 98.4 / 99.2 | 0.30 / 0.53 | 553.0 / 555.7 | 1.69 / 1.99 | 8 | 553.0 | 1.69 |
| 1 | T3OS | 105.4 / 106.3 | 1.91 / 2.07 | 629.8 / 631.8 | 9.62 / 11.66 | 8 | 629.8 | 9.62 |
| 2 | OwnDesk | 163.7 / 164.6 | 0.49 / 0.92 | 803.3 / 809.6 | 3.32 / 14.13 | 6 | 803.2 | 3.21 |
| 2 | T3OS | 141.4 / 143.3 | 2.78 / 3.00 | 869.1 / 872.6 | 87.14 / 118.13 | 6 | 869.6 | 87.76 |
| 4 | OwnDesk | 291.5 / 292.0 | 0.85 / 1.60 | 1,292.8 / 1,301.1 | 6.58 / 7.55 | 6 | 1,292.8 | 6.76 |
| 4 | T3OS | 213.3 / 214.8 | 4.17 / 4.35 | 1,342.3 / 1,350.4 | 220.00 / 368.36 | 6 | 1,344.9 | 236.14 |

### Paired changes in primary rate

| Arm | Reference | Faster VMs | Rate change [95% interval] | With stops [95% interval] |
| --- | --- | --- | --- | --- |
| OwnDesk | T3OS | 2/8 | -13.6% [-25.7%, -1.9%] | -7.3% [-15.1%, -0.3%] |

## Pause change with both controls

[Actions run 51905742806](https://github.com/imraghavojha/owndesk/actions/runs/51905742806) · [Hosts](51905742806/hosts.csv) · [Per VM](51905742806/per-vm.csv) · [All endpoints](51905742806/summary.csv) · [Effects](51905742806/effects.csv) · [Failures](51905742806/failures.csv) · [Batch history](51905742806/inventory.csv) · [Tool stages](51905742806/calls.csv) · [Common jobs](51905742806/common.csv)

### Cold primary jobs

| Desks | Arm | Inputs | Correct | Input s | Done s | All input s | All done s | Correct/h | Turnover/h |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 72 | 72/72 | 1.49 / 2.13 | 2.02 / 2.60 | 1.49 / 2.13 | 2.02 / 2.60 | 1,757 | 1,574 |
| 1 | T3OS | 58 | 57/72 | 0.72 / 2.56 | 0.91 / 2.70 | 0.78 / — | 0.94 / — | 986 | 873 |
| 1 | 40 ms | 72 | 72/72 | 1.39 / 2.00 | 1.68 / 2.36 | 1.39 / 2.00 | 1.68 / 2.36 | 2,004 | 1,761 |
| 2 | OwnDesk | 144 | 144/144 | 2.00 / 3.02 | 2.49 / 3.74 | 2.00 / 3.02 | 2.49 / 3.74 | 2,643 | 2,324 |
| 2 | T3OS | 125 | 118/144 | 1.16 / 1.60 | 1.34 / 2.12 | 1.20 / — | 1.46 / — | 1,706 | 1,486 |
| 2 | 40 ms | 144 | 144/144 | 1.91 / 2.89 | 2.22 / 3.42 | 1.91 / 2.89 | 2.22 / 3.42 | 3,036 | 2,616 |
| 4 | OwnDesk | 288 | 288/288 | 3.76 / 6.14 | 4.46 / 7.12 | 3.76 / 6.14 | 4.46 / 7.12 | 2,966 | 2,578 |
| 4 | T3OS | 252 | 237/288 | 1.91 / 3.06 | 2.66 / 3.90 | 2.03 / — | 2.94 / — | 1,991 | 1,847 |
| 4 | 40 ms | 288 | 288/288 | 3.66 / 5.61 | 4.17 / 6.60 | 3.66 / 5.61 | 4.17 / 6.60 | 3,201 | 2,750 |
| all | OwnDesk | 504 | 504/504 | 2.80 / 5.82 | 3.39 / 6.87 | 2.80 / 5.82 | 3.39 / 6.87 | 2,617 | 2,297 |
| all | T3OS | 435 | 412/504 | 1.26 / 2.99 | 1.62 / 3.76 | 1.50 / — | 2.05 / — | 1,675 | 1,509 |
| all | 40 ms | 504 | 504/504 | 2.72 / 5.39 | 3.14 / 6.09 | 2.72 / 5.39 | 3.14 / 6.09 | 2,908 | 2,512 |

| Desks | Arm | Wall s | CPU s | CPU s/correct | Active cores | PSS MiB | Private screen s | Stop s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 147.6 | 134.8 | 1.87 | 0.91 | 155 / 563 | 0.67 / 0.87 | 0.24 / 0.32 |
| 1 | T3OS | 208.1 | 91.0 | 1.60 | 0.44 | 203 / 648 | 0.18 / 0.19 | 0.11 / 5.08 |
| 1 | 40 ms | 129.3 | 134.4 | 1.87 | 1.04 | 154 / 563 | 0.69 / 0.87 | 0.25 / 0.36 |
| 2 | OwnDesk | 196.1 | 281.7 | 1.96 | 1.44 | 265 / 829 | 0.99 / 1.28 | 0.35 / 0.53 |
| 2 | T3OS | 249.0 | 190.5 | 1.61 | 0.77 | 284 / 916 | 0.19 / 0.22 | 0.17 / 5.12 |
| 2 | 40 ms | 170.7 | 280.4 | 1.95 | 1.64 | 266 / 826 | 0.96 / 1.27 | 0.38 / 0.51 |
| 4 | OwnDesk | 349.5 | 617.3 | 2.14 | 1.77 | 482 / 1,351 | 1.97 / 2.81 | 0.69 / 1.21 |
| 4 | T3OS | 428.6 | 427.3 | 1.80 | 1.00 | 445 / 1,434 | 0.25 / 0.31 | 0.29 / 0.64 |
| 4 | 40 ms | 323.9 | 613.3 | 2.13 | 1.89 | 481 / 1,363 | 1.93 / 2.70 | 0.68 / 1.22 |
| all | OwnDesk | 693.2 | 1,033.8 | 2.05 | 1.49 | 482 / 1,335 | 1.52 / 2.69 | 0.35 / 0.94 |
| all | T3OS | 885.7 | 708.8 | 1.72 | 0.80 | 444 / 1,407 | 0.22 / 0.30 | 0.16 / 5.08 |
| all | 40 ms | 624.0 | 1,028.1 | 2.04 | 1.65 | 481 / 1,338 | 1.51 / 2.61 | 0.39 / 0.95 |

### Task outcomes by type

| Task | Arm | Inputs | Correct | Input s | Done s | Correct/h | Turnover/h |
| --- | --- | --- | --- | --- | --- | --- | --- |
| native | OwnDesk | 84 | 84/84 | 2.26 / 3.63 | 2.73 / 4.07 | 3,533 | 3,066 |
| native | T3OS | 76 | 76/84 | 0.77 / 1.19 | 0.86 / 1.31 | 3,739 | 3,536 |
| native | 40 ms | 84 | 84/84 | 2.22 / 3.78 | 2.43 / 4.00 | 3,912 | 3,357 |
| form | OwnDesk | 84 | 84/84 | 3.70 / 6.61 | 4.59 / 7.40 | 2,043 | 1,825 |
| form | T3OS | 71 | 68/84 | 1.86 / 3.70 | 2.30 / 4.00 | 1,457 | 1,304 |
| form | 40 ms | 84 | 84/84 | 3.67 / 6.10 | 4.15 / 6.67 | 2,296 | 2,023 |
| mixed | OwnDesk | 84 | 84/84 | 3.87 / 6.27 | 4.64 / 7.78 | 2,140 | 1,853 |
| mixed | T3OS | 73 | 64/84 | 1.99 / 3.09 | 2.71 / 3.83 | 1,254 | 1,052 |
| mixed | 40 ms | 84 | 84/84 | 3.64 / 6.13 | 4.42 / 7.55 | 2,326 | 1,992 |
| unicode | OwnDesk | 84 | 84/84 | 2.99 / 4.86 | 3.67 / 5.57 | 2,615 | 2,313 |
| unicode | T3OS | 68 | 60/84 | 1.72 / 2.24 | 3.36 / 4.09 | 795 | 780 |
| unicode | 40 ms | 84 | 84/84 | 2.89 / 4.66 | 3.28 / 5.06 | 3,043 | 2,622 |
| recovery | OwnDesk | 84 | 84/84 | 2.21 / 3.66 | 2.95 / 4.69 | 3,092 | 2,728 |
| recovery | T3OS | 73 | 70/84 | 0.75 / 1.14 | 1.12 / 1.72 | 2,659 | 2,551 |
| recovery | 40 ms | 84 | 84/84 | 2.15 / 3.53 | 2.62 / 4.37 | 3,521 | 3,036 |
| visit | OwnDesk | 84 | 84/84 | 3.47 / 5.62 | 3.64 / 5.76 | 2,884 | 2,504 |
| visit | T3OS | 74 | 74/84 | 1.81 / 3.10 | 2.07 / 3.30 | 2,824 | 2,162 |
| visit | 40 ms | 84 | 84/84 | 3.25 / 5.40 | 3.43 / 5.56 | 3,034 | 2,604 |
| tools | OwnDesk | 84 | 84/84 | 4.87 / 7.38 | 5.33 / 8.00 | 2,097 | 1,857 |
| tools | T3OS | 81 | 78/84 | 2.14 / 3.50 | 2.46 / 3.80 | 2,076 | 1,565 |
| tools | 40 ms | 84 | 84/84 | 4.90 / 8.62 | 5.36 / 8.89 | 1,942 | 1,732 |

| Arm | Phase | All recorded errors |
| --- | --- | --- |
| T3OS | native | 8 × `focus:editor` |
| T3OS | form | 3 × `download`, 13 × `input-form` |
| T3OS | mixed | 11 × `copy`, 9 × `focus:editor` |
| T3OS | unicode | 24 × `focus:editor` |
| T3OS | recovery | 11 × `focus:editor`, 3 × `saved-note` |
| T3OS | visit | 4 × `enrollment-failed`, 6 × `input-identify` |
| T3OS | return | 4 × `input-start` |
| T3OS | tools | 3 × `download`, 3 × `input-form` |
| T3OS | queue | 27 × `focus:editor` |
| T3OS | admission | 4 × `focus:editor` |

After some launches, Mousepad was active at timeout without the requested ticket in its title. The counts below include the queue. These observations do not establish a dialog or crash.

| Arm | VM seed | Editor launches missing title |
| --- | --- | --- |
| T3OS | 17205 | 44 |
| T3OS | 17206 | 18 |

### Enrollment and second transaction

[Full-cycle rates](51905742806/visit-cycle.csv) charge both submissions and both teardowns to the confirmed second order. Remembered counts include attempts that reached the return page and may still have failed.

| Arm | Enrolled | Return page reached | Remembered | Confirmed | Both stops included /h |
| --- | --- | --- | --- | --- | --- |
| 40 ms | 84/84 | 84 | 84 | 84 | 1,213 |
| OwnDesk | 84/84 | 84 | 84 | 84 | 1,170 |
| T3OS | 80/84 | 80 | 0 | 74 | 1,122 |

### Common FIFO queue and separate admission probe

| Slots | Arm | Correct | Admit s | Input s | Done s | Correct/h | CPU s/correct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 36/36 | 1.87 / 4.08 | 3.03 / 5.62 | 3.45 / 6.05 | 1,917 | 1.50 |
| 1 | T3OS | 33/36 | 0.61 / 12.30 | 1.08 / 4.43 | 1.17 / 4.51 | 1,972 | 0.70 |
| 1 | 40 ms | 36/36 | 1.46 / 3.34 | 2.47 / 4.74 | 2.81 / 4.93 | 2,408 | 1.48 |
| 2 | OwnDesk | 72/72 | 2.31 / 5.28 | 3.73 / 7.10 | 4.16 / 7.53 | 3,150 | 1.53 |
| 2 | T3OS | 60/72 | 0.72 / 24.64 | 1.22 / 2.18 | 1.31 / 2.28 | 2,234 | 0.83 |
| 2 | 40 ms | 72/72 | 1.96 / 4.48 | 3.43 / 6.23 | 3.62 / 6.43 | 3,734 | 1.51 |
| 4 | OwnDesk | 144/144 | 3.84 / 9.31 | 6.43 / 12.46 | 6.97 / 12.93 | 3,884 | 1.63 |
| 4 | T3OS | 132/144 | 1.20 / 12.53 | 2.12 / 3.97 | 2.23 / 4.11 | 5,928 | 0.72 |
| 4 | 40 ms | 144/144 | 3.32 / 8.39 | 6.06 / 11.72 | 6.29 / 11.93 | 4,205 | 1.63 |
| all | OwnDesk | 252/252 | 2.96 / 8.20 | 4.77 / 10.90 | 5.20 / 11.46 | 3,201 | 1.58 |
| all | T3OS | 225/252 | 1.07 / 12.53 | 1.74 / 3.91 | 1.83 / 4.01 | 3,416 | 0.74 |
| all | 40 ms | 252/252 | 2.63 / 7.46 | 4.16 / 10.03 | 4.34 / 10.45 | 3,680 | 1.58 |

[Product admission](51905742806/admission.csv) holds two active clients and starts releasing one after a second. The third client must save its own file and the survivor must remain usable.

| Arm | Probe passed | Queued | Saved before release | Third save s |
| --- | --- | --- | --- | --- |
| OwnDesk | 12/12 | 12 | 0 | 2.35 / 2.83 |
| T3OS | 8/12 | N/A | 8 | 0.42 / 0.50 |
| 40 ms | 12/12 | 12 | 0 | 2.30 / 2.64 |

### Idle after connection and form attempts

Bare and form columns include all measured intervals. The last three columns restrict form holds to VMs where every arm completed every download at that width. Values in those last two columns are medians.

| Desks | Arm | Bare MiB | Bare mCPU | Form MiB | Form mCPU | Matched VMs | Matched MiB | Matched mCPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 98.7 / 99.7 | 0.33 / 0.51 | 553.6 / 554.6 | 1.75 / 1.98 | 11 | 553.6 | 1.76 |
| 1 | T3OS | 105.6 / 106.6 | 1.87 / 2.32 | 627.4 / 632.6 | 10.33 / 13.43 | 11 | 628.1 | 10.68 |
| 1 | 40 ms | 98.8 / 99.3 | 0.31 / 0.48 | 553.0 / 556.5 | 2.04 / 2.46 | 11 | 553.0 | 2.09 |
| 2 | OwnDesk | 163.9 / 164.7 | 0.50 / 0.89 | 803.0 / 808.9 | 3.33 / 3.78 | 10 | 803.0 | 3.25 |
| 2 | T3OS | 141.4 / 143.3 | 2.89 / 3.29 | 870.9 / 875.2 | 102.43 / 234.86 | 10 | 871.0 | 103.02 |
| 2 | 40 ms | 164.1 / 165.1 | 0.48 / 13.80 | 803.7 / 806.4 | 3.53 / 4.27 | 10 | 803.7 | 3.53 |
| 4 | OwnDesk | 291.5 / 292.4 | 0.76 / 0.97 | 1,293.7 / 1,302.1 | 6.37 / 7.62 | 3 | 1,298.6 | 7.21 |
| 4 | T3OS | 213.1 / 214.4 | 4.09 / 5.12 | 1,338.1 / 1,349.1 | 13.15 / 355.80 | 3 | 1,343.5 | 305.59 |
| 4 | 40 ms | 291.4 / 292.5 | 0.82 / 1.53 | 1,294.1 / 1,297.0 | 6.25 / 19.62 | 3 | 1,292.2 | 6.82 |

### Paired changes in primary rate

| Arm | Reference | Faster VMs | Rate change [95% interval] | With stops [95% interval] |
| --- | --- | --- | --- | --- |
| OwnDesk | T3OS | 10/12 | +56.3% [+13.2%, +118.4%] | +52.2% [+14.5%, +105.7%] |
| 40 ms | OwnDesk | 11/12 | +11.1% [+6.9%, +16.0%] | +9.3% [+5.8%, +13.5%] |
| 40 ms | T3OS | 11/12 | +73.6% [+28.0%, +138.6%] | +66.4% [+26.3%, +121.0%] |

## Original Openbox plus pause change

[Actions run 51906806551](https://github.com/imraghavojha/owndesk/actions/runs/51906806551) · [Hosts](51906806551/hosts.csv) · [Per VM](51906806551/per-vm.csv) · [All endpoints](51906806551/summary.csv) · [Effects](51906806551/effects.csv) · [Failures](51906806551/failures.csv) · [Batch history](51906806551/inventory.csv) · [Tool stages](51906806551/calls.csv) · [Common jobs](51906806551/common.csv)

### Cold primary jobs

| Desks | Arm | Inputs | Correct | Input s | Done s | All input s | All done s | Correct/h | Turnover/h |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 36 | 36/36 | 1.55 / 2.16 | 2.05 / 2.84 | 1.55 / 2.16 | 2.05 / 2.84 | 1,700 | 1,519 |
| 1 | T3OS | 30 | 30/36 | 0.79 / 1.17 | 0.87 / 2.32 | 0.79 / — | 0.99 / — | 1,171 | 1,018 |
| 1 | Openbox + 40 ms | 30 | 30/36 | 1.11 / 1.57 | 1.30 / 2.03 | 1.24 / — | 1.44 / — | 893 | 833 |
| 2 | OwnDesk | 72 | 72/72 | 2.04 / 2.91 | 2.57 / 3.68 | 2.04 / 2.91 | 2.57 / 3.68 | 2,699 | 2,339 |
| 2 | T3OS | 63 | 61/72 | 1.17 / 1.56 | 1.39 / 2.09 | 1.22 / — | 1.45 / — | 1,968 | 1,542 |
| 2 | Openbox + 40 ms | 60 | 59/72 | 1.59 / 2.21 | 1.79 / 2.77 | 1.71 / — | 1.98 / — | 1,487 | 1,366 |
| 4 | OwnDesk | 144 | 144/144 | 3.74 / 5.92 | 4.44 / 6.76 | 3.74 / 5.92 | 4.44 / 6.76 | 2,971 | 2,580 |
| 4 | T3OS | 135 | 126/144 | 1.94 / 3.10 | 2.79 / 3.93 | 1.94 / — | 2.91 / — | 2,312 | 2,042 |
| 4 | Openbox + 40 ms | 120 | 118/144 | 2.74 / 4.11 | 3.19 / 4.91 | 3.03 / — | 3.42 / — | 2,234 | 1,980 |
| all | OwnDesk | 252 | 252/252 | 2.79 / 5.61 | 3.41 / 6.44 | 2.79 / 5.61 | 3.41 / 6.44 | 2,616 | 2,285 |
| all | T3OS | 228 | 217/252 | 1.27 / 2.99 | 1.68 / 3.86 | 1.45 / — | 2.09 / — | 1,953 | 1,660 |
| all | Openbox + 40 ms | 210 | 207/252 | 1.74 / 3.99 | 2.17 / 4.73 | 2.04 / — | 2.53 / — | 1,641 | 1,491 |

| Desks | Arm | Wall s | CPU s | CPU s/correct | Active cores | PSS MiB | Private screen s | Stop s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 76.2 | 68.6 | 1.91 | 0.90 | 155 / 564 | 0.77 / 0.87 | 0.25 / 0.41 |
| 1 | T3OS | 92.2 | 44.6 | 1.49 | 0.48 | 202 / 651 | 0.18 / 0.20 | 0.12 / 5.08 |
| 1 | Openbox + 40 ms | 121.0 | 52.9 | 1.76 | 0.44 | 164 / 579 | 0.40 / 0.45 | 0.25 / 0.32 |
| 2 | OwnDesk | 96.0 | 142.7 | 1.98 | 1.49 | 265 / 827 | 0.98 / 1.26 | 0.36 / 0.79 |
| 2 | T3OS | 111.6 | 93.8 | 1.54 | 0.84 | 284 / 916 | 0.19 / 0.22 | 0.16 / 5.27 |
| 2 | Openbox + 40 ms | 142.9 | 109.5 | 1.86 | 0.77 | 250 / 820 | 0.44 / 0.56 | 0.34 / 0.48 |
| 4 | OwnDesk | 174.5 | 312.4 | 2.17 | 1.79 | 482 / 1,367 | 1.98 / 2.78 | 0.71 / 1.21 |
| 4 | T3OS | 196.2 | 201.9 | 1.60 | 1.03 | 444 / 1,453 | 0.25 / 0.31 | 0.29 / 5.31 |
| 4 | Openbox + 40 ms | 190.2 | 231.9 | 1.97 | 1.22 | 416 / 1,305 | 0.76 / 1.04 | 0.62 / 1.19 |
| all | OwnDesk | 346.8 | 523.7 | 2.08 | 1.51 | 482 / 1,339 | 1.51 / 2.72 | 0.37 / 0.97 |
| all | T3OS | 400.0 | 340.3 | 1.57 | 0.85 | 444 / 1,369 | 0.23 / 0.30 | 0.16 / 5.25 |
| all | Openbox + 40 ms | 454.0 | 394.4 | 1.91 | 0.87 | 416 / 1,279 | 0.61 / 0.96 | 0.34 / 0.86 |

### Task outcomes by type

| Task | Arm | Inputs | Correct | Input s | Done s | Correct/h | Turnover/h |
| --- | --- | --- | --- | --- | --- | --- | --- |
| native | OwnDesk | 42 | 42/42 | 2.39 / 3.47 | 2.81 / 3.90 | 3,447 | 3,008 |
| native | T3OS | 35 | 35/42 | 0.75 / 1.08 | 0.84 / 1.17 | 2,634 | 2,520 |
| native | Openbox + 40 ms | 42 | 42/42 | 1.45 / 2.06 | 1.67 / 2.24 | 5,271 | 4,329 |
| form | OwnDesk | 42 | 42/42 | 3.69 / 6.07 | 4.45 / 6.88 | 2,086 | 1,852 |
| form | T3OS | 39 | 38/42 | 1.94 / 3.63 | 2.22 / 3.92 | 1,897 | 1,423 |
| form | Openbox + 40 ms | 42 | 41/42 | 2.70 / 4.32 | 3.22 / 4.73 | 2,866 | 2,473 |
| mixed | OwnDesk | 42 | 42/42 | 3.65 / 5.92 | 4.39 / 7.09 | 2,187 | 1,884 |
| mixed | T3OS | 39 | 34/42 | 1.91 / 3.10 | 2.46 / 3.81 | 1,727 | 1,278 |
| mixed | Openbox + 40 ms | 42 | 42/42 | 2.38 / 4.11 | 3.30 / 5.57 | 2,867 | 2,383 |
| unicode | OwnDesk | 42 | 42/42 | 2.88 / 4.84 | 3.54 / 5.55 | 2,553 | 2,257 |
| unicode | T3OS | 35 | 33/42 | 1.79 / 2.29 | 3.39 / 4.51 | 992 | 970 |
| unicode | Openbox + 40 ms | 0 | 0/42 | — / — | — / — | 0 | 0 |
| recovery | OwnDesk | 42 | 42/42 | 2.19 / 3.57 | 3.08 / 4.60 | 3,080 | 2,682 |
| recovery | T3OS | 41 | 38/42 | 0.76 / 1.64 | 1.13 / 2.15 | 2,843 | 2,724 |
| recovery | Openbox + 40 ms | 42 | 40/42 | 1.26 / 2.04 | 1.80 / 2.75 | 3,446 | 3,024 |
| visit | OwnDesk | 42 | 42/42 | 3.48 / 5.61 | 3.60 / 5.74 | 2,855 | 2,458 |
| visit | T3OS | 39 | 39/42 | 1.76 / 2.99 | 1.95 / 3.19 | 3,399 | 2,502 |
| visit | Openbox + 40 ms | 42 | 42/42 | 2.44 / 3.64 | 2.53 / 3.89 | 3,894 | 3,255 |
| tools | OwnDesk | 42 | 42/42 | 4.73 / 7.70 | 5.17 / 8.28 | 2,035 | 1,800 |
| tools | T3OS | 40 | 39/42 | 1.91 / 3.28 | 2.51 / 3.75 | 2,278 | 1,728 |
| tools | Openbox + 40 ms | 42 | 42/42 | 3.64 / 5.65 | 4.13 / 6.38 | 2,432 | 2,131 |

| Arm | Phase | All recorded errors |
| --- | --- | --- |
| T3OS | native | 7 × `focus:editor` |
| T3OS | form | 1 × `download`, 3 × `input-form` |
| T3OS | mixed | 3 × `copy`, 5 × `focus:editor` |
| T3OS | unicode | 9 × `focus:editor` |
| T3OS | recovery | 1 × `focus:editor`, 3 × `saved-note` |
| T3OS | visit | 1 × `enrollment-failed`, 2 × `input-identify` |
| T3OS | return | 1 × `input-start` |
| T3OS | tools | 1 × `download`, 2 × `input-form` |
| T3OS | queue | 12 × `focus:editor` |
| T3OS | admission | 1 × `focus:editor` |
| Openbox + 40 ms | form | 1 × `duplicate-download` |
| Openbox + 40 ms | unicode | 42 × `focus:editor` |
| Openbox + 40 ms | recovery | 2 × `saved-note` |

After some launches, Mousepad was active at timeout without the requested ticket in its title. The counts below include the queue. These observations do not establish a dialog or crash.

| Arm | VM seed | Editor launches missing title |
| --- | --- | --- |
| T3OS | 17201 | 28 |

### Enrollment and second transaction

[Full-cycle rates](51906806551/visit-cycle.csv) charge both submissions and both teardowns to the confirmed second order. Remembered counts include attempts that reached the return page and may still have failed.

| Arm | Enrolled | Return page reached | Remembered | Confirmed | Both stops included /h |
| --- | --- | --- | --- | --- | --- |
| Openbox + 40 ms | 42/42 | 42 | 42 | 42 | 1,508 |
| OwnDesk | 42/42 | 42 | 42 | 42 | 1,147 |
| T3OS | 41/42 | 41 | 0 | 39 | 1,310 |

### Common FIFO queue and separate admission probe

| Slots | Arm | Correct | Admit s | Input s | Done s | Correct/h | CPU s/correct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 18/18 | 1.87 / 4.25 | 3.10 / 5.82 | 3.53 / 6.25 | 1,894 | 1.52 |
| 1 | T3OS | 18/18 | 0.60 / 3.46 | 1.16 / 3.85 | 1.25 / 3.94 | 4,733 | 0.54 |
| 1 | Openbox + 40 ms | 18/18 | 1.18 / 2.72 | 2.04 / 3.75 | 2.26 / 3.93 | 2,898 | 0.94 |
| 2 | OwnDesk | 36/36 | 2.26 / 5.10 | 3.85 / 6.91 | 4.28 / 7.34 | 3,148 | 1.53 |
| 2 | T3OS | 36/36 | 0.79 / 1.83 | 1.37 / 2.41 | 1.48 / 2.51 | 8,799 | 0.53 |
| 2 | Openbox + 40 ms | 36/36 | 1.42 / 3.04 | 2.36 / 4.09 | 2.55 / 4.28 | 5,194 | 0.93 |
| 4 | OwnDesk | 72/72 | 3.84 / 9.44 | 6.70 / 12.08 | 7.24 / 12.82 | 3,776 | 1.64 |
| 4 | T3OS | 60/72 | 1.23 / 24.91 | 2.11 / 3.72 | 2.21 / 3.96 | 3,827 | 0.87 |
| 4 | Openbox + 40 ms | 72/72 | 2.14 / 5.50 | 3.70 / 7.11 | 4.03 / 7.31 | 6,443 | 0.99 |
| all | OwnDesk | 126/126 | 3.02 / 8.60 | 4.96 / 11.76 | 5.38 / 12.21 | 3,149 | 1.59 |
| all | T3OS | 114/126 | 1.06 / 12.55 | 1.66 / 3.72 | 1.75 / 3.94 | 4,836 | 0.71 |
| all | Openbox + 40 ms | 126/126 | 1.67 / 5.15 | 2.76 / 6.72 | 3.04 / 6.95 | 5,181 | 0.96 |

[Product admission](51906806551/admission.csv) holds two active clients and starts releasing one after a second. The third client must save its own file and the survivor must remain usable.

| Arm | Probe passed | Queued | Saved before release | Third save s |
| --- | --- | --- | --- | --- |
| OwnDesk | 6/6 | 6 | 0 | 2.43 / 2.77 |
| T3OS | 5/6 | N/A | 5 | 0.44 / 0.67 |
| Openbox + 40 ms | 6/6 | 6 | 0 | 2.01 / 2.25 |

### Idle after connection and form attempts

Bare and form columns include all measured intervals. The last three columns restrict form holds to VMs where every arm completed every download at that width. Values in those last two columns are medians.

| Desks | Arm | Bare MiB | Bare mCPU | Form MiB | Form mCPU | Matched VMs | Matched MiB | Matched mCPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 98.6 / 99.2 | 0.32 / 0.39 | 552.2 / 554.3 | 1.73 / 1.95 | 6 | 552.2 | 1.73 |
| 1 | T3OS | 105.7 / 106.5 | 1.79 / 2.08 | 628.4 / 633.0 | 10.40 / 12.90 | 6 | 628.4 | 10.40 |
| 1 | Openbox + 40 ms | 53.6 / 53.9 | 0.14 / 0.21 | 517.5 / 519.2 | 1.88 / 2.07 | 6 | 517.5 | 1.88 |
| 2 | OwnDesk | 164.0 / 164.6 | 0.47 / 0.55 | 804.4 / 807.6 | 3.41 / 14.08 | 4 | 804.4 | 3.41 |
| 2 | T3OS | 141.1 / 142.5 | 2.83 / 3.05 | 869.2 / 872.9 | 14.69 / 195.34 | 4 | 870.1 | 18.56 |
| 2 | Openbox + 40 ms | 85.5 / 85.8 | 0.14 / 0.18 | 735.3 / 735.6 | 3.40 / 4.03 | 4 | 735.2 | 3.07 |
| 4 | OwnDesk | 291.5 / 292.7 | 0.79 / 1.43 | 1,293.4 / 1,297.6 | 6.27 / 6.96 | 3 | 1,293.4 | 6.88 |
| 4 | T3OS | 212.8 / 214.6 | 4.25 / 4.50 | 1,344.0 / 1,347.0 | 145.40 / 370.14 | 3 | 1,345.6 | 227.69 |
| 4 | Openbox + 40 ms | 145.7 / 146.3 | 0.14 / 0.18 | 1,159.8 / 1,163.0 | 5.93 / 7.21 | 3 | 1,158.4 | 6.74 |

### Paired changes in primary rate

| Arm | Reference | Faster VMs | Rate change [95% interval] | With stops [95% interval] |
| --- | --- | --- | --- | --- |
| OwnDesk | T3OS | 2/6 | +33.9% [-23.1%, +144.4%] | +37.7% [-13.9%, +134.7%] |
| Openbox + 40 ms | OwnDesk | 0/6 | -37.3% [-40.7%, -32.9%] | -34.7% [-38.3%, -30.5%] |
| Openbox + 40 ms | T3OS | 1/6 | -16.0% [-53.8%, +60.8%] | -10.1% [-45.3%, +61.9%] |

## Final Openbox with noninteractive switching plus pause change

[Actions run 51908779387](https://github.com/imraghavojha/owndesk/actions/runs/51908779387) · [Hosts](51908779387/hosts.csv) · [Per VM](51908779387/per-vm.csv) · [All endpoints](51908779387/summary.csv) · [Effects](51908779387/effects.csv) · [Failures](51908779387/failures.csv) · [Batch history](51908779387/inventory.csv) · [Tool stages](51908779387/calls.csv) · [Common jobs](51908779387/common.csv)

### Cold primary jobs

| Desks | Arm | Inputs | Correct | Input s | Done s | All input s | All done s | Correct/h | Turnover/h |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 36 | 36/36 | 1.43 / 1.95 | 1.89 / 2.63 | 1.43 / 1.95 | 1.89 / 2.63 | 1,851 | 1,656 |
| 1 | T3OS | 36 | 36/36 | 0.68 / 1.16 | 0.83 / 2.30 | 0.68 / 1.16 | 0.83 / 2.30 | 3,347 | 2,088 |
| 1 | Openbox + 40 ms | 36 | 36/36 | 1.06 / 1.41 | 1.35 / 1.76 | 1.06 / 1.41 | 1.35 / 1.76 | 2,766 | 2,386 |
| 2 | OwnDesk | 72 | 72/72 | 1.88 / 2.54 | 2.31 / 3.28 | 1.88 / 2.54 | 2.31 / 3.28 | 2,935 | 2,578 |
| 2 | T3OS | 66 | 64/72 | 1.05 / 1.34 | 1.29 / 2.34 | 1.08 / — | 1.33 / — | 2,655 | 2,258 |
| 2 | Openbox + 40 ms | 72 | 72/72 | 1.35 / 2.01 | 1.53 / 2.43 | 1.35 / 2.01 | 1.53 / 2.43 | 4,040 | 3,429 |
| 4 | OwnDesk | 144 | 144/144 | 3.49 / 7.97 | 3.98 / 8.74 | 3.49 / 7.97 | 3.98 / 8.74 | 3,150 | 2,743 |
| 4 | T3OS | 136 | 134/144 | 1.72 / 2.77 | 2.48 / 4.23 | 1.82 / — | 2.55 / — | 3,672 | 3,081 |
| 4 | Openbox + 40 ms | 144 | 144/144 | 2.19 / 3.55 | 2.51 / 4.15 | 2.19 / 3.55 | 2.51 / 4.15 | 5,100 | 4,208 |
| all | OwnDesk | 252 | 252/252 | 2.56 / 5.16 | 3.12 / 5.92 | 2.56 / 5.16 | 3.12 / 5.92 | 2,810 | 2,466 |
| all | T3OS | 238 | 234/252 | 1.14 / 2.60 | 1.43 / 3.39 | 1.15 / — | 1.51 / — | 3,279 | 2,627 |
| all | Openbox + 40 ms | 252 | 252/252 | 1.60 / 3.45 | 1.97 / 3.99 | 1.60 / 3.45 | 1.97 / 3.99 | 4,266 | 3,584 |

| Desks | Arm | Wall s | CPU s | CPU s/correct | Active cores | PSS MiB | Private screen s | Stop s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 70.0 | 61.0 | 1.69 | 0.87 | 155 / 565 | 0.64 / 0.77 | 0.24 / 0.31 |
| 1 | T3OS | 38.7 | 38.4 | 1.07 | 0.99 | 203 / 649 | 0.17 / 0.18 | 0.10 / 5.13 |
| 1 | Openbox + 40 ms | 46.9 | 41.5 | 1.15 | 0.89 | 167 / 578 | 0.38 / 0.41 | 0.20 / 0.25 |
| 2 | OwnDesk | 88.3 | 127.0 | 1.76 | 1.44 | 265 / 827 | 0.86 / 1.04 | 0.33 / 0.45 |
| 2 | T3OS | 86.8 | 80.1 | 1.25 | 0.92 | 284 / 916 | 0.18 / 0.20 | 0.14 / 5.15 |
| 2 | Openbox + 40 ms | 64.2 | 87.6 | 1.22 | 1.37 | 254 / 815 | 0.42 / 0.50 | 0.32 / 0.44 |
| 4 | OwnDesk | 164.6 | 276.5 | 1.92 | 1.68 | 481 / 1,373 | 1.75 / 2.16 | 0.60 / 1.14 |
| 4 | T3OS | 131.4 | 176.3 | 1.32 | 1.34 | 444 / 1,441 | 0.24 / 0.28 | 0.27 / 5.23 |
| 4 | Openbox + 40 ms | 101.7 | 183.4 | 1.27 | 1.80 | 422 / 1,292 | 0.67 / 0.83 | 0.56 / 0.97 |
| all | OwnDesk | 322.9 | 464.4 | 1.84 | 1.44 | 481 / 1,335 | 1.47 / 2.14 | 0.33 / 0.89 |
| all | T3OS | 256.9 | 294.9 | 1.26 | 1.15 | 444 / 1,414 | 0.22 / 0.27 | 0.14 / 5.14 |
| all | Openbox + 40 ms | 212.7 | 312.6 | 1.24 | 1.47 | 422 / 1,278 | 0.54 / 0.83 | 0.32 / 0.77 |

### Task outcomes by type

| Task | Arm | Inputs | Correct | Input s | Done s | Correct/h | Turnover/h |
| --- | --- | --- | --- | --- | --- | --- | --- |
| native | OwnDesk | 42 | 42/42 | 2.21 / 2.99 | 2.64 / 3.52 | 3,779 | 3,295 |
| native | T3OS | 42 | 42/42 | 0.76 / 0.94 | 0.85 / 1.04 | 12,309 | 10,600 |
| native | Openbox + 40 ms | 42 | 42/42 | 1.19 / 1.78 | 1.38 / 2.07 | 5,326 | 4,446 |
| form | OwnDesk | 42 | 42/42 | 4.04 / 8.93 | 4.89 / 9.68 | 2,117 | 1,902 |
| form | T3OS | 39 | 39/42 | 2.05 / 3.10 | 2.36 / 3.30 | 2,719 | 1,743 |
| form | Openbox + 40 ms | 42 | 42/42 | 2.59 / 3.60 | 3.10 / 4.01 | 3,341 | 2,876 |
| mixed | OwnDesk | 42 | 42/42 | 3.80 / 7.99 | 4.65 / 8.83 | 2,300 | 1,980 |
| mixed | T3OS | 41 | 41/42 | 1.68 / 2.60 | 2.56 / 3.36 | 3,859 | 3,062 |
| mixed | Openbox + 40 ms | 42 | 42/42 | 2.41 / 3.62 | 3.34 / 4.52 | 3,339 | 2,777 |
| unicode | OwnDesk | 42 | 42/42 | 2.90 / 3.88 | 3.56 / 4.57 | 2,826 | 2,494 |
| unicode | T3OS | 41 | 40/42 | 1.62 / 1.96 | 3.19 / 4.63 | 2,473 | 2,369 |
| unicode | Openbox + 40 ms | 42 | 42/42 | 1.71 / 2.29 | 2.01 / 2.59 | 4,660 | 3,880 |
| recovery | OwnDesk | 42 | 42/42 | 2.29 / 2.93 | 3.00 / 3.89 | 3,368 | 2,977 |
| recovery | T3OS | 42 | 39/42 | 0.75 / 0.95 | 1.12 / 1.47 | 4,116 | 3,925 |
| recovery | Openbox + 40 ms | 42 | 42/42 | 1.16 / 1.62 | 1.62 / 2.25 | 5,661 | 4,731 |
| visit | OwnDesk | 42 | 42/42 | 3.09 / 4.41 | 3.40 / 4.58 | 3,194 | 2,766 |
| visit | T3OS | 33 | 33/42 | 2.02 / 2.38 | 2.20 / 2.60 | 1,905 | 1,465 |
| visit | Openbox + 40 ms | 42 | 42/42 | 2.08 / 3.39 | 2.25 / 3.53 | 4,371 | 3,673 |
| tools | OwnDesk | 42 | 42/42 | 4.61 / 6.26 | 5.15 / 6.99 | 2,300 | 2,030 |
| tools | T3OS | 42 | 41/42 | 1.91 / 2.58 | 2.26 / 3.00 | 3,142 | 2,231 |
| tools | Openbox + 40 ms | 42 | 42/42 | 3.43 / 5.23 | 4.21 / 5.93 | 2,633 | 2,319 |

| Arm | Phase | All recorded errors |
| --- | --- | --- |
| T3OS | form | 3 × `input-form` |
| T3OS | mixed | 1 × `copy` |
| T3OS | unicode | 2 × `focus:editor` |
| T3OS | recovery | 3 × `saved-note` |
| T3OS | visit | 1 × `enrollment-failed`, 8 × `input-identify` |
| T3OS | return | 1 × `input-start` |
| T3OS | tools | 1 × `download` |

### Enrollment and second transaction

[Full-cycle rates](51908779387/visit-cycle.csv) charge both submissions and both teardowns to the confirmed second order. Remembered counts include attempts that reached the return page and may still have failed.

| Arm | Enrolled | Return page reached | Remembered | Confirmed | Both stops included /h |
| --- | --- | --- | --- | --- | --- |
| Openbox + 40 ms | 42/42 | 42 | 42 | 42 | 1,687 |
| OwnDesk | 42/42 | 42 | 42 | 42 | 1,291 |
| T3OS | 41/42 | 41 | 0 | 33 | 923 |

### Common FIFO queue and separate admission probe

| Slots | Arm | Correct | Admit s | Input s | Done s | Correct/h | CPU s/correct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 18/18 | 1.85 / 3.91 | 2.97 / 5.17 | 3.40 / 5.59 | 2,034 | 1.34 |
| 1 | T3OS | 18/18 | 0.60 / 1.51 | 1.01 / 1.94 | 1.10 / 2.03 | 5,924 | 0.46 |
| 1 | Openbox + 40 ms | 18/18 | 1.11 / 2.54 | 1.87 / 3.32 | 2.05 / 3.51 | 3,244 | 0.81 |
| 2 | OwnDesk | 36/36 | 2.10 / 4.50 | 3.44 / 5.91 | 3.88 / 6.54 | 3,376 | 1.37 |
| 2 | T3OS | 36/36 | 0.68 / 1.46 | 1.17 / 2.03 | 1.26 / 2.12 | 10,184 | 0.46 |
| 2 | Openbox + 40 ms | 36/36 | 1.27 / 2.77 | 2.08 / 3.58 | 2.30 / 3.77 | 5,601 | 0.83 |
| 4 | OwnDesk | 72/72 | 3.43 / 11.71 | 6.45 / 14.18 | 6.88 / 14.61 | 3,858 | 1.49 |
| 4 | T3OS | 72/72 | 1.04 / 2.34 | 1.82 / 3.28 | 1.91 / 3.37 | 13,566 | 0.47 |
| 4 | Openbox + 40 ms | 72/72 | 1.83 / 4.07 | 3.09 / 5.43 | 3.34 / 5.66 | 7,516 | 0.86 |
| all | OwnDesk | 126/126 | 3.10 / 8.77 | 5.17 / 11.06 | 5.59 / 11.48 | 3,301 | 1.43 |
| all | T3OS | 126/126 | 0.98 / 2.25 | 1.61 / 3.14 | 1.69 / 3.24 | 10,605 | 0.46 |
| all | Openbox + 40 ms | 126/126 | 1.70 / 3.89 | 2.69 / 5.33 | 2.90 / 5.52 | 5,845 | 0.84 |

[Product admission](51908779387/admission.csv) holds two active clients and starts releasing one after a second. The third client must save its own file and the survivor must remain usable.

| Arm | Probe passed | Queued | Saved before release | Third save s |
| --- | --- | --- | --- | --- |
| OwnDesk | 6/6 | 6 | 0 | 2.37 / 2.59 |
| T3OS | 6/6 | N/A | 6 | 0.42 / 0.45 |
| Openbox + 40 ms | 6/6 | 6 | 0 | 2.04 / 2.12 |

### Idle after connection and form attempts

Bare and form columns include all measured intervals. The last three columns restrict form holds to VMs where every arm completed every download at that width. Values in those last two columns are medians.

| Desks | Arm | Bare MiB | Bare mCPU | Form MiB | Form mCPU | Matched VMs | Matched MiB | Matched mCPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | OwnDesk | 98.6 / 99.5 | 0.27 / 0.48 | 553.7 / 554.6 | 1.60 / 1.71 | 6 | 553.7 | 1.60 |
| 1 | T3OS | 105.1 / 106.7 | 1.72 / 2.00 | 629.0 / 632.9 | 9.82 / 78.66 | 6 | 629.0 | 9.82 |
| 1 | Openbox + 40 ms | 53.3 / 54.0 | 0.14 / 0.15 | 518.9 / 520.4 | 1.68 / 1.84 | 6 | 518.9 | 1.68 |
| 2 | OwnDesk | 163.4 / 164.7 | 0.43 / 0.49 | 803.8 / 806.8 | 2.93 / 3.75 | 5 | 803.8 | 3.12 |
| 2 | T3OS | 141.5 / 142.6 | 2.16 / 2.87 | 871.0 / 872.7 | 17.64 / 166.27 | 5 | 871.6 | 93.34 |
| 2 | Openbox + 40 ms | 85.2 / 86.1 | 0.13 / 0.16 | 736.9 / 738.4 | 3.13 / 3.44 | 5 | 736.9 | 3.13 |
| 4 | OwnDesk | 291.4 / 292.0 | 0.73 / 1.55 | 1,292.9 / 1,296.8 | 5.69 / 6.89 | 4 | 1,292.9 | 4.41 |
| 4 | T3OS | 213.1 / 214.6 | 3.37 / 4.37 | 1,344.6 / 1,352.0 | 21.51 / 240.71 | 4 | 1,346.5 | 35.12 |
| 4 | Openbox + 40 ms | 145.1 / 146.6 | 0.13 / 0.15 | 1,159.1 / 1,166.2 | 5.64 / 6.82 | 4 | 1,159.1 | 4.84 |

### Paired changes in primary rate

| Arm | Reference | Faster VMs | Rate change [95% interval] | With stops [95% interval] |
| --- | --- | --- | --- | --- |
| OwnDesk | T3OS | 2/6 | -14.3% [-25.6%, -2.9%] | -6.1% [-18.2%, +5.6%] |
| Openbox + 40 ms | OwnDesk | 6/6 | +51.8% [+41.3%, +62.0%] | +45.3% [+36.3%, +53.6%] |
| Openbox + 40 ms | T3OS | 6/6 | +30.1% [+11.5%, +53.4%] | +36.4% [+18.1%, +55.5%] |

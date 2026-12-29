# A smaller first boot with the same packages

The [cloud image change](https://github.com/imraghavojha/owndesk/commit/06cab19a79d0078e61a1af599cf3cf283baf0f07) keeps APT's package indexes compressed and discards downloaded installers after provisioning. Package lookup caches remain available, and later apt-get commands keep their normal archive policy. The configuration builds on [T3 OS's archive cleanup](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/sbin/t3os-firstboot#L285) and uses [APT's install option](https://github.com/Debian/apt/blob/main/apt-private/private-install.cc#L553-L563) to restrict cleanup to the install step.

## Paired test

[Run 52612420992](https://github.com/imraghavojha/owndesk/actions/runs/52612420992) compared the [previous profile](https://github.com/imraghavojha/owndesk/tree/0d9b73307b820a9a020dc5ac7b1634e34e8ab1f2) with the [five-line change](narrow.patch). Each Ubuntu Minimal guest had two vCPUs and 3 GiB RAM. Both guests for a release booted on the same host from clean overlays of the same base image, with the old profile first. Sizes are decimal MB of used root filesystem space after sync. The first listing runs just once. The next two timings are medians of four calls.

| Ubuntu | Profile | MB used | First package listing, ms | Show cmake, ms | Plan install, ms | After update and reinstall, MB |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 24.04 | [Before](../52612420992/24.04/before/own-metadata.jsonl) | 1,304 | 57 | 12.1 | 629 | 1,307 |
| 24.04 | [After](../52612420992/24.04/after/own-metadata.jsonl) | 1,108 | 53 | 12.2 | 680 | 1,111 |
| 26.04 | [Before](../52612420992/26.04/before/own-metadata.jsonl) | 1,519 | 88 | 16.1 | 755 | 1,521 |
| 26.04 | [After](../52612420992/26.04/after/own-metadata.jsonl) | 1,336 | 87 | 17.6 | 724 | 1,338 |

The reduction was **15.1% on 24.04 and 12.0% on 26.04**. Install planning was slower in one guest and faster in the other. Provisioning took 31 vs 30 seconds and 40 vs 44 seconds. One boot per configuration cannot establish a speed advantage. The base image download size is unchanged.

The [probe](metadata.py) checked the sorted package list, lookup output and simulated installation of CMake and Ninja. All three SHA-256 digests matched across the two profiles per release, including after updating the indexes and reinstalling `file`. There were 90,428 available names on 24.04 and 82,113 on 26.04. The [tool checks](tools.sh) also matched counts, command lists and Python imports after each extension of the image. All four guests ran a real zlib build and its tests. The raw files next to each measurement include image hashes, versions and selected timings.

## Alternatives

[Run 52609646796](https://github.com/imraghavojha/owndesk/actions/runs/52609646796) separated the package indexes from the binary lookup caches. Keeping the lists compressed saved about 86 MB and 68 MB respectively. Disabling binary caches saved another 117–121 MB but made an ordinary `apt-cache show cmake` take [roughly 820 ms](../52609646796/24.04/minimal/nocache-metadata.jsonl) and [750 ms](../52609646796/26.04/minimal/nocache-metadata.jsonl) instead of [23 ms](../52609646796/24.04/minimal/own-metadata.jsonl) and [17 ms](../52609646796/26.04/minimal/own-metadata.jsonl).

[Run 52611471393](https://github.com/imraghavojha/owndesk/actions/runs/52611471393) used [apt-get clean](packages.patch) at the end of setup. This also removed the generated caches. The next package listing took [1,348 ms](../52611471393/24.04/after/own-metadata.jsonl) and [753 ms](../52611471393/26.04/after/own-metadata.jsonl). The caches subsequently grew back, so the initial smaller numbers overstated the lasting savings.

Reproduce with the [workflow](../.github/workflows/ci.yml) using `metadata`, `packages` and `narrow` respectively. The guest script uses [Ubuntu Minimal](https://cloud-images.ubuntu.com/minimal/releases/) and verifies its signed checksums. Archive contents and available updates change over time.

## Verification of the shipped image

[Run 52613912721](https://github.com/imraghavojha/owndesk/actions/runs/52613912721) used the merged profile without a patch. The generated cloud-init files from [the focused branch](https://github.com/imraghavojha/owndesk/actions/runs/52613280153) and [the full branch](https://github.com/imraghavojha/owndesk/actions/runs/52613778362) both had SHA-256 `2020aadfc9ac2c9038fea2bb528b4317b4b823bd32cf2c1aa99ddb80d82fc7fc`. Every installed file matched.

[Ubuntu 24.04](../52613912721/24.04/minimal) used 1,108 MB with 385 packages. [Ubuntu 26.04](../52613912721/26.04/minimal) used 1,330 MB with 410 packages. Each guest ran 1,344 verified sandboxed operations and observed an edit on each of 12 concurrent watchers, with 6,026 watches per process. A successful and a failed service both retained the correct status after logout with lingering enabled. The distro namespace restriction remained enabled and the [client](client.sh) passed its sandbox probe. See the [earlier image](parity.md#shipped-cloud-profile) for the same checks before the storage change.

## Testing a different package index format

We [tried Zstandard level 3](metazst.patch) on the shipped profile. It saved another 24 MB on Ubuntu 24.04 and 20 MB on 26.04, including after refreshing the indexes and reinstalling a package. The median lookup took longer on both machines before and after that refresh. We kept the existing LZ4 format.

| Ubuntu | Format | Index MB | Root after refresh, MB | Lookup ms | Refreshed lookup ms | Refreshed plan ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [24.04](../52628849496/24.04/before/own-metadata.jsonl) | LZ4 | 56.5 | 1111.0 | 13.2 | 13.0 | 609 |
| [24.04](../52628849496/24.04/after/own-metadata.jsonl) | Zstd | 32.9 | 1086.9 | 14.8 | 14.8 | 665 |
| [26.04](../52628849496/26.04/before/own-metadata.jsonl) | LZ4 | 47.3 | 1332.6 | 15.3 | 14.7 | 665 |
| [26.04](../52628849496/26.04/after/own-metadata.jsonl) | Zstd | 27.7 | 1312.8 | 16.6 | 16.4 | 697 |

[This four-guest run](https://github.com/imraghavojha/owndesk/actions/runs/52628849496) kept the order fixed within each pair. These medians cover four commands each, on one boot per configuration. The package names, lookup output and installation plans matched by hash within each Ubuntu release. All four stages of tool, module and package inventory matched between the two formats. Provisioning took 36 versus 33 seconds on 24.04 and 45 versus 42 seconds on 26.04. Mirror latency and fixed execution order limit the comparison.

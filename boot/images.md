# Sharing the operating system across workers

**Compression saved 5.55 GB on the base disk but slowed cold launches.** A read-only template with a separate writable disk for each worker leaves the guest filesystems unchanged. This retains XFS on the working volume, where transparent filesystem compression [slowed parallel checkouts](size.md).

## Four boots of the same installation

The [hosted test](https://github.com/imraghavojha/owndesk/actions/runs/52620183298) booted a full [T3 OS installation with the OwnDesk overlay](../52620183298/26.04/original/installed.jsonl). It trimmed the guest filesystems, synced and stopped the disposable VM. After converting that disk to two read-only [qcow2 bases](../52620183298/26.04/images.jsonl), it ran `qemu-img check` and verified logical equality to the source with `qemu-img compare`. It used identical firmware state and a fresh writable overlay each time. Each worker wrote a marker that had to be absent from the next worker. Both base file checksums stayed unchanged.

| Base | Allocation, GB | Conversion, s | Base with two used overlays, GB |
| --- | ---: | ---: | ---: |
| Plain qcow2 | 10.242 | 45.16 | 11.186 |
| Zstandard qcow2 | 4.689 | 63.18 | 5.613 |

Sizes are allocated bytes in decimal GB. The source disk used 10.275 GB. Creating a new overlay took 8–9 ms. The two-worker sizes include the actual writes made by these tests. A worker that installs more tools or keeps a larger checkout will use more space.

| Run order | Login, s | Private writes, MB | 960 operations, s | CPU, s | Four checkouts, s | Cold Codex, ms | Warm Codex, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Plain 1](../52620183298/26.04/plain-1) | 13.19 | 473.2 | 56.05 | 148.99 | 13.01 | 47.6 | 9.3 |
| [Zstd 2](../52620183298/26.04/zstd-2) | 13.34 | 461.5 | 52.91 | 140.50 | 13.00 | 86.0 | 9.1 |
| [Zstd 3](../52620183298/26.04/zstd-3) | 12.95 | 461.9 | 52.39 | 139.41 | 12.50 | 83.1 | 8.7 |
| [Plain 4](../52620183298/26.04/plain-4) | 12.72 | 471.2 | 52.68 | 140.63 | 12.77 | 48.1 | 9.4 |

All four workers saw the same 1,188-package count, 63 available commands and Python module list. All 3,840 [scripted operations](native.py) and 120 [individual checkouts](../checkout/checkout.py) passed. The operations are 2,400 actual calls through Codex, half the work grouped and half ungrouped. Checkout figures are the medians for six four-worker batches with three Git worker settings. The [cold launch test](starts.py) drops guest caches before each first invocation and immediately repeats it three times. The medians cover five cold and 15 warm launches per boot. QEMU also asked the host to drop cached data for the base before each boot. This does not guarantee physical disk reads.

Two runs per format on a single AMD worker do not establish a throughput win. The cold penalty is visible for Claude and Node as well. The stock disk performed similarly in the longer checkouts and tool runs.

## Leave commonly read data uncompressed

[Six additional boots](https://github.com/imraghavojha/owndesk/actions/runs/52633492447) used a separate training boot to identify frequently read blocks on the full installation. [The converter](mixed.py) saved 953 MB of active ranges at 64 KiB granularity from 18,987 reads, compressed the rest and restored those ranges without compression. The converter and [driver](snapshot.sh) verify the logical disk before use. The training trace and disks remain private.

| [Format](../52633492447/26.04/images.jsonl) | Shared GB | Cold Codex ms | Warm Codex ms | 960 operations s | Four checkouts s |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Plain 1](../52633492447/26.04/plain-1) | 10.234 | 49.3 | 9.5 | 53.85 | 12.42 |
| [Mixed 2](../52633492447/26.04/mixed-2) | 5.216 | 48.7 | 9.6 | 53.77 | 12.83 |
| [Zstd 3](../52633492447/26.04/zstd-3) | 4.683 | 84.1 | 9.7 | 54.01 | 12.93 |
| [Zstd 4](../52633492447/26.04/zstd-4) | 4.683 | 86.3 | 9.6 | 54.27 | 12.37 |
| [Mixed 5](../52633492447/26.04/mixed-5) | 5.216 | 48.9 | 9.5 | 53.71 | 12.14 |
| [Plain 6](../52633492447/26.04/plain-6) | 10.234 | 50.2 | 9.1 | 53.61 | 12.62 |

All 3,600 Codex calls and 180 individual checkouts passed with 1,188 packages and 63 commands available. These launch measurements are for programs exercised by the training run. The mixed image saved 49% of base storage while keeping the measured launch times close to plain. It cost 204 seconds to train and 114 seconds to convert after making the plain image. This would need repeating as the image changes. **Leave the converter out of the standard build.**

## Use a clean template

This is a storage experiment. The initialized test disk contains a machine identity, SSH keys and account state. It is unsuitable for deployment or for sharing between users. Only aggregate reports were exported. For a worker fleet, start with a verified image prepared before machine initialization. Give every instance its own credentials, identity and private writes.

Reproduce with `image` in the [workflow](https://github.com/imraghavojha/owndesk/blob/c46b22cef6f466f68fe70579716a0755601d712d/.github/workflows/ci.yml). The [first attempt](https://github.com/imraghavojha/owndesk/actions/runs/52618005500) waited for an ACPI event ignored by the guest. The [successful driver](snapshot.sh) uses the upstream VM test's QEMU cleanup after sync. Both variants therefore start with identical journal state.

## Reducing the installer download

The [package layer experiment](layer.sh) repacked the verified [T3 OS v0.0.8](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/layer.sh) SquashFS using 1 MiB blocks with Zstandard level 19. The upstream file used 128 KiB blocks. The new layer occupied 1,142,767,616 bytes, down from 1,204,453,376 bytes **(5.1% less)**. Both runs compared the extracted trees in both directions with `rsync -aHAXnci --numeric-ids --delete`. All 107,269 entries, including 85,827 files, matched.

| Run | Repack, s | Original extraction, s | Repacked extraction, s |
| --- | ---: | ---: | ---: |
| [First](../52624905283/26.04/layer.jsonl) | 309.6 | 9.75 | 9.53 |
| [Repeat](../52629490814/26.04/layer.jsonl) | 209.0 | 14.73 | 14.69 |

Times to extract are medians of four full extractions and filesystem syncs per arm, alternating the first arm. The size benefit applies to distribution. Repacking after downloading the original adds work and saves no network traffic, so OwnDesk still downloads and verifies the published layer.

The first installer run booted but later hit a [Git registration race](../checkout/README.md#creating-worktrees-at-the-same-time). The [repeat](https://github.com/imraghavojha/owndesk/actions/runs/52629490814) used `T3OS_LAYER` to build the ISO from the repacked image, passed the upstream VM test, [960 Codex operations](../52629490814/26.04/native.jsonl) and [30 complete checkouts](../52629490814/26.04/checkout.jsonl). Both repacks had the same size. Their hashes differed, so the repack is not bit-for-bit reproducible.

## Choosing the setup version of Node

A [two-line installer experiment](runtime.patch) set `VP_SETUP_NODE_VERSION=lts` on both Vite+ setup paths. With Vite+ 1.12.0 the stock setup downloaded Node 24.24.0, then the unpinned environment selected 26.15.1 as well. On the [two complete installations](https://github.com/imraghavojha/owndesk/actions/runs/52631681104), the change saved **214 MB** in the Vite+ directory before opening a project that needed Node 24.

| Directory size, MB | Initial | After CLI checks | After Node 24 project |
| --- | ---: | ---: | ---: |
| [Default setup](../52631681104/26.04/defaultnode/runtime.jsonl) | 821.9 | 888.5 | 888.5 |
| [LTS setup](../52631681104/26.04/ltsnode/runtime.jsonl) | 607.9 | 674.5 | 888.5 |

The [test](runtime.py) checked versions of Node, Vite+, npm, npx, pnpm and Bun. A JavaScript module processing 32,768 values through compression, decompression and hashing produced the expected digest with Node, Bun and an npm script. A project with `.node-version` selected Node 24, produced the same result and left the default version at 26. The LTS setup needed another download to do this. Both installations had 1,188 packages and the same 63 CLI checks. The first [attempt](https://github.com/imraghavojha/owndesk/actions/runs/52630036336) rejected long Vite+ version output and was repeated after fixing the measurement.

Use the `layer` and `runtime` suites in the [workflow](https://github.com/imraghavojha/owndesk/blob/a8d60fb2efa436c3877cc99147c54184e3455983/.github/workflows/ci.yml). The runtime versions depend on the upstream installers.

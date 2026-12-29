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

## Use a clean template

This is a storage experiment. The initialized test disk contains a machine identity, SSH keys and account state. It is unsuitable for deployment or for sharing between users. Only aggregate reports were exported. For a worker fleet, start with a verified image prepared before machine initialization. Give every instance its own credentials, identity and private writes.

Reproduce with `image` in the [workflow](https://github.com/imraghavojha/owndesk/blob/c46b22cef6f466f68fe70579716a0755601d712d/.github/workflows/ci.yml). The [first attempt](https://github.com/imraghavojha/owndesk/actions/runs/52618005500) waited for an ACPI event ignored by the guest. The [successful driver](snapshot.sh) uses the upstream VM test's QEMU cleanup after sync. Both variants therefore start with identical journal state.

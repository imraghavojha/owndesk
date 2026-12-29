# Storage on six fresh installations

**Keep XFS for coding work.** Compressing both root and home saved about a third of the allocated disk image, but four simultaneous checkouts took 2.75–3.08× as long. Only compressing root saved 18% with similar checkout times. That option still has cold-start costs and a different installation layout. The released installer remains unchanged.

## Same worker, reverse order

[The experiment](https://github.com/imraghavojha/owndesk/actions/runs/52613707043) installed the [integrated build](https://github.com/imraghavojha/owndesk/blob/6ea1e7e18d40a7f161b412e570e4f73c1c9144fd/tools/t3os.sh) on three blank virtual disks per worker with the upstream installation test. The two [hosts](../52613707043/26.04/xfs-root-both/xfs/host.txt) used [different CPUs](../52613707043/26.04/both-root-xfs/xfs/host.txt). Rows follow their actual run order. All six installations retained 1,188 packages and 63 checked commands. The database and backup volume stayed on XFS.

| Host | Filesystems | Allocated GB | Codex s | Codex CPU s | Checkout 1 s | Checkout 4 s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A | [ext4 + XFS](../52613707043/26.04/xfs-root-both/xfs/) | 10.239 | 41.197 | 109.003 | 3.132 | 10.293 |
| A | [Compressed root + XFS](../52613707043/26.04/xfs-root-both/rootonly/) | 8.398 | 43.886 | 115.979 | 3.244 | 9.936 |
| A | [Compressed root + home](../52613707043/26.04/xfs-root-both/both/) | 6.881 | 42.146 | 108.676 | 6.072 | 28.283 |
| B | [Compressed root + home](../52613707043/26.04/both-root-xfs/both/) | 6.860 | 56.504 | 146.950 | 8.862 | 39.855 |
| B | [Compressed root + XFS](../52613707043/26.04/both-root-xfs/rootonly/) | 8.413 | 54.266 | 144.010 | 4.239 | 13.425 |
| B | [ext4 + XFS](../52613707043/26.04/both-root-xfs/xfs/) | 10.255 | 54.227 | 142.879 | 4.518 | 12.941 |

* **Allocated GB** measures host blocks for the live qcow2 disk after the [guest synced and trimmed](sizing.sh), in decimal gigabytes. It includes filesystem metadata. It does not measure nominal disk capacity, installer download size or free space reported inside the guest.
* **Codex** sums 32 independent [app-server runs](native.py) per machine. Each uses a local Responses endpoint and real sandboxed commands under the installed session policy. One or four agents complete a small coding repair or a data task, separately and in groups. All 5,760 underlying operations passed. Elapsed time ends at the last turn, CPU includes teardown. No inference time.
* **Checkout** is the median wall time for linked worktree creation plus status at the indicated concurrency. Each cell contains two rounds with three Git worker settings. The [driver](../checkout/checkout.py) verifies 41,725 paths by regenerating the Git tree for each worktree outside timing. All 180 worktrees passed.
* All VM tests ran on shared hosted infrastructure. Only two workers performed the sequence. The comparison changes filesystem and compression together. It cannot isolate either contribution. No readout here justifies modifying a running host.

## Cold reads

The [launch test](starts.py) drops the disposable guest's page cache five times per executable. The host page cache may remain warm. After each first launch there are three warm launches. All version and package-resolution output hashes matched across layouts within each worker. All 120 Node tests passed a 1 MiB compression round trip.

| Host | Layout | Cold Codex ms | Cold Claude ms | Cold Node ms | Cold Bun ms | Warm Codex ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A | ext4 + XFS | 33.0 | 121.6 | 45.1 | 38.7 | 7.5 |
| A | Compressed root + XFS | 33.9 | 85.1 | 47.6 | 53.0 | 7.9 |
| A | Both compressed | 131.1 | 147.7 | 76.2 | 65.3 | 7.1 |
| B | ext4 + XFS | 50.0 | 144.0 | 66.4 | 54.5 | 9.5 |
| B | Compressed root + XFS | 51.7 | 131.9 | 73.1 | 76.6 | 10.1 |
| B | Both compressed | 197.9 | 226.3 | 114.1 | 90.2 | 9.1 |

## Reproduction boundary

The [workflow at the experiment revision](https://github.com/imraghavojha/owndesk/blob/ae9c0f221ad45b609b9ee79eaa5258e8ec73bd1d/.github/workflows/ci.yml) uses `layouts` and [this sequence](paired.sh). The [root patch](root.patch) provisions a **test-only, empty 256 GiB UEFI guest** with a fixed 100 GB logical root in place of automatic LVM sizing. The [home patch](zstd.patch) changes the filesystem for newly created homes. Both use Btrfs with forced Zstandard level 1. These patches are unsuitable for existing systems or general installation. Incomplete earlier runs lost access to the hosted KVM device on the second launch. Both complete runs rechecked access immediately before each launch.

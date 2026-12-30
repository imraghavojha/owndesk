# Reusable Linux workers

## Stage the OS packages

An [unprivileged image build and eight boots](https://github.com/imraghavojha/owndesk/actions/runs/52636200577) compared signed Ubuntu Minimal disks with [the same packages preinstalled](template.sh) in a never-booted overlay. Both paths used the normal cloud-init profile and refreshed the package indexes. The slow builder paid for itself after about 13 sequential launches on each host. A faster builder changes that estimate.

| Ubuntu | Base | Shared MB | Worker MB | Ready s | Verified s |
| --- | --- | ---: | ---: | ---: | ---: |
| [24.04](../52636200577/24.04/minimal/template.jsonl) | Stock | 245 | 818 | 45.4 | 54.2 |
| 24.04 | Prepared | 471 | 185 | 19.1 | 28.1 |
| [26.04](../52636200577/26.04/minimal/template.jsonl) | Stock | 404 | 794 | 33.2 | 40.6 |
| 26.04 | Prepared | 635 | 173 | 12.9 | 20.6 |

Sizes are allocated bytes in decimal MB. The worker column is a private system overlay after testing. Times are medians of two runs each in prepared, stock, stock, prepared order. The clock starts just before making the VM seed and disk. Ready ends at cloud-init completion. Verified includes checking tool digests, a C build and tests, Python environment creation and resource checks. The control and prepared machines had identical installed package hashes on each OS, distinct machine IDs, fresh SSH host and login keys and independent writes. Rebuilding over a booted disk failed as intended.

One-time preparation including sparsification, compression and disk comparison took 324.7 and 252.9 seconds after downloading Ubuntu. The image builder warned about missing KVM group membership. A [follow-up](https://github.com/imraghavojha/owndesk/actions/runs/52645183086) requiring acceleration confirmed the builder could fall back to emulation on these hosts. The worker boots themselves used KVM.

## Reuse the project separately

[The first complete launcher test](https://github.com/imraghavojha/owndesk/actions/runs/52644049076) used stock images, including all normal first-boot costs. The [launcher](https://github.com/imraghavojha/owndesk/blob/9461f18476f9538b5414b6dbee58c14ba0625626/tools/worker.sh) created a separate project disk for a seed. Two fresh machines started together with the same read-only project backing file. Each machine booted a private system disk.

| Ubuntu | Project base MB | Project writes MB | System writes MB | New disks and keys ms | Ready s |
| --- | ---: | ---: | ---: | ---: | ---: |
| [24.04](../52644049076/24.04/minimal/workers.jsonl) | 37.1 | 2.76, 2.83 | 1,310, 1,310 | 39, 39 | 38.0, 38.2 |
| [26.04](../52644049076/26.04/minimal/workers.jsonl) | 34.3 | 2.89, 2.96 | 1,288, 1,288 | 46, 47 | 51.5, 49.1 |

A prebuilt zlib library and Python virtual environment remained at `/work`. The [trial](https://github.com/imraghavojha/owndesk/blob/65ede54d2de53100a17d37030c966dd308564914/boot/workers.sh) checked the original library digest in each VM, ran the virtualenv’s pip launcher and 16 upstream T3 OS tests, installed Codex CLI 0.180.0 on each fresh worker, and edited a different diagnostic inside its workspace-write sandbox. Each new binary contained the expected diagnostic. All three zlib tests passed in each VM, each patch applied to the original source, and the backing file checksums stayed unchanged. The note about package hashes above concerns the separate OS preparation trial.

We compared machine identifiers and keys only on the disposable hosts. No private keys or images are included. These trials measure provisioning, disk usage and scripted edits. They do not measure model accuracy or compare whole-system speed against a running T3 OS machine.

## From a new machine to a checked patch

[The paired trial](https://github.com/imraghavojha/owndesk/actions/runs/52645752948) started two VMs at a time in prepared, fresh, fresh, prepared order. Each prepared VM got a private overlay on a preinstalled OS disk and another on the project disk. Each fresh VM used stock Ubuntu, installed the same tools and built the same project from scratch. Both paths ran the same commands after setup.

| Ubuntu | Path | To verified patch s | Tests and edit s | Private disks per worker MB | Four workers with shared bases GB |
| --- | --- | ---: | ---: | ---: | ---: |
| [24.04](../52645752948/24.04/minimal/workers.jsonl) | Fresh | 53.14 | 5.35 | 1,350 | 5.65 |
| 24.04 | Prepared | 22.98 | 5.30 | 165 | 1.68 |
| [26.04](../52645752948/26.04/minimal/workers.jsonl) | Fresh | 69.00 | 7.49 | 1,326 | 5.71 |
| 26.04 | Prepared | 27.66 | 7.86 | 152 | 1.80 |

Times and per-worker storage are medians of four fresh identities per row. Total time starts at disk creation and ends after checking the exact staged patch in a clean clone. It includes waiting for SSH, package updates, setup and the coding task. The gains came from avoiding repeated setup. Test and edit times were similar. Network and mirror speeds affect both paths.

The storage total counts the allocated system and project disks for all four workers, plus either the original Ubuntu disk or the prepared system and project bases. It excludes temporary image building files, superseded downloads and the seed VM’s disposable system disk. The numbers are decimal units, measured after syncing and unmounting the project disks.

After acquiring Ubuntu, preparing the OS and one project cost [63 seconds](../52645752948/24.04/minimal/template.jsonl) on 24.04 and [96 seconds](../52645752948/26.04/minimal/template.jsonl) on 26.04. At these measured rates the time investment would pay back during the third pair of workers. A [follow-up with the download included](https://github.com/imraghavojha/owndesk/actions/runs/52646643108) built and checked the OS alone in [64.7](../52646643108/24.04/minimal/template.jsonl) and [72.2](../52646643108/26.04/minimal/template.jsonl) seconds. Both runs required KVM for the image preparation appliance as well as for the workers.

The [driver](https://github.com/imraghavojha/owndesk/blob/05227d0a1d3403565e1b2c1a6b4cf90ab6c60d2f/boot/workers.sh) checked the Python environment, upstream T3 OS tests and zlib build. The [client](worker_client.py) drove eight fixed tool calls per worker through Codex CLI 0.180.0 with its normal workspace-write sandbox and a local response server. Each worker changed a different diagnostic, tested the recompiled library and exported a binary Git patch. All 16 patches applied to the original checkout. Machine IDs, host keys and login keys differed. The read-only bases retained their digests. This compares two ways to run OwnDesk. A model did not choose the calls.

## Skip package installation on a prepared worker

A prepared OS already contains the command-line tools. [The first-boot change](https://github.com/imraghavojha/owndesk/commit/3b0b1e938f6d5a9b0d2bd03894646a9a10ba6381) checks package status locally and contacts the Ubuntu mirrors only if a required package is missing. A [26-guest experiment](https://github.com/imraghavojha/owndesk/actions/runs/52653554742) compared the two startup paths with the same package and project disks. Each release started two pairs per path, in opposite orders. Times and sizes are medians per worker.

| Ubuntu | Package handling | Ready, s | Through successful tests, s | System overlay, MB |
| --- | --- | ---: | ---: | ---: |
| [24.04](../52653554742/24.04/minimal/workers.jsonl) | Refresh | 16.27 | 22.75 | 157.3 |
| 24.04 | Already installed | 12.97 | 19.23 | 31.6 |
| [26.04](../52653554742/26.04/minimal/workers.jsonl) | Refresh | 14.05 | 21.23 | 149.3 |
| 26.04 | Already installed | 12.55 | 18.79 | 28.1 |

The ready timer includes disk creation. Add `setup_ms` and `tests_ms` to `ready_ms` for the second time column. It ends when the worker finishes checking its edit. Patch transfer back to the host and the final application check come later. The 24 non-seed workers passed both checks. The two releases added about 2.8 and 3.0 MB per prepared worker respectively.

Each release also ran a seed, two fresh installs and two prepared workers with QEMU external networking disabled. The four disconnected workers completed the coding task without mirror downloads. The [24.04](../52653554742/24.04/minimal/packages.txt) and [26.04](../52653554742/26.04/minimal/packages.txt) package inventory digests matched across all 13 guests within each release. Prepared images need regular rebuilds to pick up updates.

Run the [pinned workflow](https://github.com/imraghavojha/owndesk/blob/03033e0609109b37b2f5c2952e00afd881ac205d/.github/workflows/ci.yml) with `offline`. The [driver](https://github.com/imraghavojha/owndesk/blob/03033e0609109b37b2f5c2952e00afd881ac205d/boot/workers.sh) checks first-boot logs, package consistency, separate identities and unchanged backing images.

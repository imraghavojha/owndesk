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

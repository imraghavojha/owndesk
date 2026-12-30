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

## Put the agent client in the base image

The [optional recipe](https://github.com/imraghavojha/owndesk/blob/d24829d0132a6657ae9cbc26738df4f169e7acd5/tools/codex.sh) installs a checksum-pinned [Codex CLI 0.180.0](https://github.com/openai/codex/releases/tag/rust-v0.180.0) and a link to the shell guide for new users. Login credentials stay out of the base. Run `tools/ubuntu.sh --prepare 26.04 ../prepared tools/codex.sh` on a build host with the [image tools](https://github.com/imraghavojha/owndesk/blob/d24829d0132a6657ae9cbc26738df4f169e7acd5/docs/agents.md#prepare-a-base-for-repeated-vm-launches).

The [first trial](https://github.com/imraghavojha/owndesk/actions/runs/52680215987) prepared two images and ran two fresh workers per release with external networking disabled. The [driver](https://github.com/imraghavojha/owndesk/blob/60557f02c93c0f23393d22e5ba483e638fe2655e/boot/prebuilt.sh) applied the [recipe patch](https://github.com/imraghavojha/owndesk/blob/60557f02c93c0f23393d22e5ba483e638fe2655e/boot/client.patch) before building. The two scripts match the files shipped in [d24829d](https://github.com/imraghavojha/owndesk/commit/d24829d0132a6657ae9cbc26738df4f169e7acd5).

| Ubuntu | Download, build and check base | Allocated base | Client checked, s | Through verified patch and sync, s |
| --- | ---: | ---: | ---: | ---: |
| [24.04](../52680215987/24.04/prepared.jsonl) | [78 s](../52680215987/24.04/host.txt) | 683 MB | 42.68, 42.51 | 61.39, 61.28 |
| [26.04](../52680215987/26.04/prepared.jsonl) | [76 s](../52680215987/26.04/host.txt) | 847 MB | 11.70, 11.60 | 32.31, 30.61 |

Worker timers start before disk creation. Each guest received a fresh [zlib checkout](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf), configured and built it, ran eight scripted calls through the sandboxed CLI and tested the edit in a clean checkout with `make test test64`. The driver required three successful test markers, matched the patch to the edited source and checked for credential files. After the timer it retrieved the patch and checked it against the original on the host. Machine, host key and login identities differed. The base retained its digest. This measures provisioning and execution with fixed calls. A live model would need access to a provider.

### First login and cloud initialization

Two follow-ups used the released recipe and logged the first successful SSH command and the end of `cloud-init status --wait` separately. Each pair started with ordinary networking, then ran a new guest with QEMU external traffic blocked, a static address and no default route. Both columns give seconds from worker creation. The follow-up `ready_ms` ends before the client checks. The `transfer_ms` field includes collecting diagnostics and inspecting identity as well as the source transfer.

| Ubuntu | Network | First SSH | Cloud initialization complete |
| --- | --- | ---: | ---: |
| 24.04 | Ordinary | [9.47](../52681206968/24.04/prepared.jsonl), [8.54](../52681847860/24.04/prepared.jsonl) | 11.10, 10.31 |
| 24.04 | Disconnected | 7.70, 9.53 | 41.13, 10.53 |
| 26.04 | Ordinary | [13.49](../52681206968/26.04/prepared.jsonl), [11.69](../52681847860/26.04/prepared.jsonl) | 15.44, 13.09 |
| 26.04 | Disconnected | 11.72, 10.67 | 12.14, 11.56 |

All eight additional workers returned valid patches. The 24.04 delay [occurred after SSH was available](../52681206968/24.04/host.txt) and [did not recur with more detailed timing](../52681847860/24.04/host.txt). The responsible service is unknown. Retain the initialization check. To reproduce, run `prebuilt` with the [first](https://github.com/imraghavojha/owndesk/blob/9d94327f5075ded560f69c2ec2dc82f83e91fa1b/boot/prebuilt.sh) or [instrumented](https://github.com/imraghavojha/owndesk/blob/f695f893e0117176208b2d6b00dc4898cb1b89b0/boot/prebuilt.sh) driver.

## Smaller cloud user data

[Cloud-init accepts gzip](https://docs.cloud-init.io/en/latest/explanation/format/gzip.html) and [EC2 limits raw user data to 16 KiB](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html). The [workflow](https://github.com/imraghavojha/owndesk/blob/bd60fed6f71a961a0b894472435c6b55232da13e/.github/workflows/ci.yml) includes both forms. The compressed payload took [7,959 bytes](../52680926744/24.04/host.txt), down from 23,216. This packages the four shell tools and guide. It excludes the optional client.

The [boot test](https://github.com/imraghavojha/owndesk/blob/d7a9ac8b17503a66f8ceffb3ecbba6bffabde66f/boot/compressed.sh) supplied the gzip file through QEMU NoCloud and compared the installed bytes with their sources. [Ubuntu 24.04](../52680926744/24.04/compressed.jsonl) and [26.04](../52680926744/26.04/compressed.jsonl) both rejected a test-only regression patch and returned a [complete T3 OS fix](https://github.com/pingdotgg/t3os/commit/ef47bd50154a4e56a5189a71fbbe90059a343e8f) byte for byte over SSH. The compressed digest matched the [downloaded release candidate](https://github.com/imraghavojha/owndesk/actions/runs/52681477899). EC2 itself was outside this test.

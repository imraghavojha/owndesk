# Booting a coding VM

The [earlier three-tool profile](https://github.com/imraghavojha/owndesk/blob/63cef9275bf9ec85d11df922ff8bb621abb73b96/tools/cloud-init.sh) generated this [cloud-init file](owndesk.yaml). It is **12,402 bytes of user data**. It requires a fresh Ubuntu cloud image, a source of SSH access and access to distro package mirrors. It provides common shell, Git, Python, C and C++ tools. Supply the agent client and project-specific runtimes separately.

We tested on disposable hosted Linux workers. [The boot script](boot.sh) verifies the signed Ubuntu checksum manifest with the Ubuntu cloud image keyring. Each profile starts with a fresh qcow2 overlay, two virtual CPUs, 3 GiB of memory, 15 GiB of virtual disk and no display. The harness supplies a temporary public key. It waits for login and cloud-init completion, checks the hashes of the five files installed by OwnDesk and validates the profile schema.

[The guest checks](verify.sh) run as the ordinary login user. For both coding profiles they set up a venv, read Git status, search source, compile [zlib](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf), run upstream static, shared and 64-bit tests, check a compression round trip byte for byte and run a SQLite query. The original OwnDesk checks also cover capacity, two parallel checks, a deliberate failed check, an MCP shell request and two stateful Python calls. No inference, credentials for a model or application-specific optimizations are involved.

## Focused two-tool profile

[The focused branch](https://github.com/imraghavojha/owndesk/tree/4b88d5013e33ddd22c6cd20a9a60ed62de327e29) keeps capacity reporting and concurrent checks. It omits the experimental MCP server. Its [CI artifact](https://github.com/imraghavojha/owndesk/actions/runs/52578107425) contains the following verified files.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| owndesk-headless.tar.gz | 2,945 | `72414f5d594d1d256c6248319ecb6f7a692968782e4a7d9de877ebca0d687674` |
| owndesk-headless.yaml | 6,649 | `4b8fb4c5202e8e74d1c6a02fa76ea4f60ed78fb2e570e010901d22343d468117` |

[Run 52578254141](https://github.com/imraghavojha/owndesk/actions/runs/52578254141) generated the same cloud-init bytes from that commit. Both versions of Ubuntu passed the coding checks, automatic concurrency selection, a deliberate failure and a 50% CPU user scope. The table uses decimal GB. The base package row installs T3 OS v0.0.8's base list in the same guest image. A full T3 OS install includes more components. Each configuration booted once.

| Guest | Installed packages | Root GB | Configure, build and test s |
| --- | ---: | ---: | ---: |
| [24.04 base](../52578254141/24.04/base.txt) | 664 | 1.967 | — |
| [24.04 OwnDesk](../52578254141/24.04/own.txt) | 719 | 2.298 | 3.51 |
| [26.04 base](../52578254141/26.04/base.txt) | 674 | 2.263 | — |
| [26.04 OwnDesk](../52578254141/26.04/own.txt) | 721 | 2.602 | 2.56 |
| [26.04 T3 OS base packages](../52578254141/26.04/t3base.txt) | 998 | 4.009 | 2.58 |

Root usage was 35.1% lower with the narrower profile on 26.04. The build times were effectively tied. Tools such as Go, Git LFS, ffmpeg and the GitHub CLI need separate provisioning in the smaller profile. Select `core` to generate and test these bytes from source. Select `boot` for the earlier three-tool profile.

## Earlier Ubuntu 26.04 comparison

[Run 52572796104](https://github.com/imraghavojha/owndesk/actions/runs/52572796104) used the [same base image and worker](../52572796104/26.04/host.txt) for all three guests. The same source checkout was transferred before measuring space in each. Root disk includes the OS, filesystem overhead, packages, logs and the checkout. Package size is the sum of installed sizes in the Debian package database. Memory available is one reading of the guest's MemAvailable, taken after boot. Timing includes only configure, build and upstream tests in that column. Each guest ran once.

| Profile | Installed packages | Package MiB | Root disk GB | Available MiB | Running services | Build and test s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Ubuntu with package lists refreshed](../52572796104/26.04/base.txt) | 674 | 1609.7 | 2.263 | 2462.2 | 21 | — |
| [OwnDesk coding profile](../52572796104/26.04/own.txt) | 721 | 1853.9 | 2.602 | 2345.9 | 21 | 2.54 |
| [T3 OS base package list](../52572796104/26.04/t3base.txt) | 998 | 2869.6 | 4.009 | 2360.9 | 21 | 2.57 |

The coding profile uses **1.41 GB less space** here because it ships a narrower toolset. For example, T3 OS includes Go, FFmpeg, ImageMagick and networking tools. The build times are effectively tied. These numbers cannot establish a ranking between complete operating systems.

The third guest installed the [T3 OS v0.0.8 base package list](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/lib/t3os/packages.sh#L11-L14) with [its apt flags](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/sbin/t3os-firstboot#L16-L17) and Ubuntu repositories. The test skips disk partitioning, kernel changes, GitHub's own apt source, upgrades, hardware setup, client and desktop installation, remote access configuration and firstboot services. Provisioning includes variable downloads. Do not compare network-bound provisioning speed from these single runs.

## Earlier boots and failures

- [The first run](https://github.com/imraghavojha/owndesk/actions/runs/52570460050) booted the base guests. The hosted runner denied KVM access when launching each second guest. The workflow now grants the disposable runner user access immediately before each launch.
- [The next run](https://github.com/imraghavojha/owndesk/actions/runs/52570853243) passed the [24.04](../52570853243/24.04/own.txt) and [26.04](../52570853243/26.04/own.txt) OwnDesk checks. Root disk on 24.04 was 2.298 GB. This earlier harness transferred the source only into coding guests. Non-root schema validation emitted datasource permission warnings while validating the supplied file successfully.
- That job failed on the 26.04 comparison guest. We initially used cloud-init's packages module for T3 OS's list. Its installed-name check rejected `dnsutils`. Using apt directly on the same list passed. We confirmed `/usr/bin/dig` came from `bind9-dnsutils`. This was a problem with the first comparison harness.

To reproduce, select `boot` in the [manual workflow](../.github/workflows/ci.yml). The comparison targets 26.04. For the earlier two-version smoke test see [revision ceb342c](https://github.com/imraghavojha/owndesk/tree/ceb342ce8166a6ff3f1a64bca3b1d2b73e469045/boot). The Ubuntu release URL rolls forward. Keep the recorded image SHA-256 when comparing workers.

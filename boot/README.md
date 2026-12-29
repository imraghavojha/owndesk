# Booting a coding VM

The [earlier three-tool profile](https://github.com/imraghavojha/owndesk/blob/63cef9275bf9ec85d11df922ff8bb621abb73b96/tools/cloud-init.sh) generated this [cloud-init file](owndesk.yaml). It is **12,402 bytes of user data**. It requires a fresh Ubuntu cloud image, a source of SSH access and access to distro package mirrors. It provides common shell, Git, Python, C and C++ tools. Supply the agent client and project-specific runtimes separately.

We tested on disposable hosted Linux workers. [The boot script](boot.sh) verifies the signed Ubuntu checksum manifest with the Ubuntu cloud image keyring. Each profile starts with a fresh qcow2 overlay, two virtual CPUs, 3 GiB of memory, 15 GiB of virtual disk and no display. The harness supplies a temporary public key. It waits for login and cloud-init completion, checks the hashes of the five files installed by OwnDesk and validates the profile schema.

[The guest checks](verify.sh) run as the ordinary login user. For both coding profiles they set up a venv, read Git status, search source, compile [zlib](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf), run upstream static, shared and 64-bit tests, check a compression round trip byte for byte and run a SQLite query. The original OwnDesk checks also cover capacity, two parallel checks, a deliberate failed check, an MCP shell request and two stateful Python calls. No inference, credentials for a model or application-specific optimizations are involved.

## Named jobs on the three-tool profile

[0735d3a](https://github.com/imraghavojha/owndesk/tree/0735d3a172f72aaf316d39c9f473f10f7613d4aa) adds an optional wrapper for transient systemd user services. The new package has no dependency on the experimental MCP tool. We verified the checksums of the [CI artifact](https://github.com/imraghavojha/owndesk/actions/runs/52588245357), compared each installed tool, the license and notes against the archive and used the unpacked job helper to run two checks.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| owndesk-headless.tar.gz | 3,968 | `43339e653ed21067c2b8ddba7bf719fe9bcd93ef5281162481c5a6c17434c718` |
| owndesk-headless.yaml | 10,315 | `9931e1f56c9d39f1d30d1d3ebf22d2d0e52c1a4eba7d0ffb9727a493aed4f042` |

These are the archive and installation instructions. Ubuntu, packages from its mirrors and agent clients cost extra disk space.

[Run 52588462848](https://github.com/imraghavojha/owndesk/actions/runs/52588462848) verified the generated cloud-init file against this hash. The [driver](jobs.sh) started a delayed test of a real zlib build and a separate job that exited with 7. It checked for running jobs, disconnected for 31 seconds and reconnected in another directory. [24.04](../52588462848/24.04/minimal/own.txt) and [26.04](../52588462848/26.04/minimal/own.txt) both passed.

- With stock session settings both jobs disappeared on logout. The wrapper rejected the missing results, kept their start logs and let the caller clean them up.
- With lingering enabled, all three zlib tests passed, compressed data round-tripped, the failing job reported 7, and the output and error logs matched. The test checked that cleanup removed the jobs and logs.
- The [user service tests](https://github.com/imraghavojha/owndesk/blob/0735d3a172f72aaf316d39c9f473f10f7613d4aa/tests/owndesk-job.sh) also verify duplicate names, timeouts and a process terminated by SIGTERM. A signal can produce `Result=success` with `ExecMainStatus=15`, so the wrapper checks both.

Run the `named` suite to reproduce the SSH tests. The package leaves login settings unchanged. Use [the setup instructions](https://github.com/imraghavojha/owndesk/blob/0735d3a172f72aaf316d39c9f473f10f7613d4aa/docs/agents.md#keep-a-job-running-after-ssh-logout) for dedicated accounts that should keep working after logout.

## Sandboxed client on the two-tool profile

[Commit 90f95e7](https://github.com/imraghavojha/owndesk/tree/90f95e7104754bb21227f4a27b7170d4eb8173b0) includes Bubblewrap and handles Ubuntu's user namespace restriction. [The CI artifact](https://github.com/imraghavojha/owndesk/actions/runs/52584244180) contains two tools, agent notes and the license, plus a separate cloud-init file.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| owndesk-headless.tar.gz | 3,009 | `80738a2cae48ed85968034fac3504ccbad0b3a11a080d2a3ecf2a69640c972aa` |
| owndesk-headless.yaml | 7,265 | `c21e14a32fb348dfb803e1f6eb84e3c25ce7fb4cb4f7795fbed5ece69e6911a7` |

[Run 52584386620](https://github.com/imraghavojha/owndesk/actions/runs/52584386620) regenerated and checked the same cloud-init SHA before boot. Each new Ubuntu Minimal guest passed the coding checks and the sandbox probe with the system restriction enabled. Neither required a follow-up repair. The probes verified workspace writes and denied sibling writes. After SSH logout the delayed jobs disappeared on both stock accounts. Both guests retained the expected output and exit statuses with lingering enabled.

| Guest | Packages | Root GB after boot | Root GB after checks and client setup | Verified tool calls |
| --- | ---: | ---: | ---: | ---: |
| [24.04](../52584386620/24.04/minimal/own.txt) | 404 | 1.318 | 1.852 | [1,344](../52584386620/24.04/minimal/own.jsonl) |
| [26.04](../52584386620/26.04/minimal/own.txt) | 406 | 1.505 | 2.037 | [1,344](../52584386620/26.04/minimal/own.jsonl) |

Each guest ran both [shell profiles](#client-setup-and-isolation) with a scripted provider. Across all coding and analysis batches the T3 OS shell took 39.69 s on 24.04 and 43.60 s on 26.04. The ordinary shell took 40.00 s and 43.46 s respectively. The differences were below 1% in total on each guest. The experiment checks readiness and gives no evidence of a general speed advantage. Select `ready` in the [workflow](../.github/workflows/ci.yml) to reproduce it.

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

## Standard and Minimal images

[Run 52580375531](https://github.com/imraghavojha/owndesk/actions/runs/52580375531) compared standard Ubuntu Server and [Ubuntu Minimal](https://cloud-images.ubuntu.com/minimal/releases/) images. For each release the same worker booted a fresh disk for each profile, first on the standard image, then on Minimal. Both sets used the same memory, CPU count, source checkout and package requests. This holds the requested tools constant within a pair. Dependencies and default system services can differ. Host reports include image checksums, compressed bytes and the cloud-init checksum. Disk and download use decimal GB and MB. First boot time includes waiting for the package mirror. The checks ran once per row.

| Guest | Download MB | Installed packages | Root GB | Running services | First boot s | Build and test s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [24.04 standard, OwnDesk](../52580375531/24.04/standard/own.txt) | 608 | 719 | 2.298 | 19 | 59 | 3.05 |
| [24.04 minimal, OwnDesk](../52580375531/24.04/minimal/own.txt) | 245 | 402 | 1.316 | 12 | 186 | 2.76 |
| [26.04 standard, OwnDesk](../52580375531/26.04/standard/own.txt) | 846 | 721 | 2.602 | 21 | 38 | 2.69 |
| [26.04 minimal, OwnDesk](../52580375531/26.04/minimal/own.txt) | 404 | 405 | 1.500 | 13 | 31 | 2.53 |
| [26.04 standard, T3 OS base packages](../52580375531/26.04/standard/t3base.txt) | 846 | 998 | 4.009 | 21 | 71 | 2.67 |
| [26.04 minimal, T3 OS base packages](../52580375531/26.04/minimal/t3base.txt) | 404 | 715 | 2.931 | 13 | 66 | 2.54 |

Minimal cut root usage by 42–43% for OwnDesk and 26.9% for the T3 OS base list. Both extended guests also checked Git LFS, the GitHub CLI, Pillow and an offline Go build, among other tools. All passed. The 24.04 Minimal run needed 118 additional packages and took longer to complete than its standard counterpart. There is too little data to rank build or boot speed. These measurements precede the sandbox dependency change. Select `compact` to reproduce them.

## Client setup and isolation

On [the first client run](https://github.com/imraghavojha/owndesk/actions/runs/52582408362), the smaller 26.04 guest needed Ubuntu's `bubblewrap` package to run a sandboxed command. The 26.04 guest with T3 OS base packages already worked. On 24.04 the smaller guest also needed the [packaged AppArmor profile](https://developers.openai.com/codex/concepts/sandboxing#prerequisites). We recorded a failure there even after installing Bubblewrap alone. [The second run](https://github.com/imraghavojha/owndesk/actions/runs/52583165417) confirmed the fix with the kernel's unprivileged user namespace restriction still enabled. The [client script](client.sh) verifies that a command can write inside its directory and cannot create a sibling file outside. It reports setup separately. A regular guest user installed the standalone CLI 0.180.0 with a pinned installer and no credentials. Its package directory measured 516,239,262 bytes. That cost is additional to the table above.

[The replay driver](client.py) uses a loopback provider to exercise real Codex processes with a fixed sequence. It selects workspace-write for coding and read-only for analysis. Each guest runs both the T3 OS hook and the ordinary shell. Per task and shell, four repetitions at each of one, two and four simultaneous sessions produce 28 sessions and 336 verified operations. Coding checks include an initially failing test, an edit and a clean test result. The other tasks use JSON and SQLite. The table sums cohort elapsed times in seconds. The first-request column averages client startup to the first request in milliseconds across all coding and analysis sessions. No external inference is timed. Only measurement lines have been retained from guest setup logs in this series.

| Guest and raw records | T3 OS hook coding s | Shell coding s | Hook analysis s | Shell analysis s | First request hook / shell ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| [24.04 OwnDesk](../52583165417/24.04/minimal/own.jsonl) | 12.723 | 12.759 | 14.090 | 14.108 | 225 / 243 |
| [26.04 OwnDesk](../52583165417/26.04/minimal/own.jsonl) | 20.138 | 19.886 | 21.228 | 21.000 | 414 / 452 |
| [26.04 T3 OS base](../52583165417/26.04/minimal/t3base.jsonl) | 20.243 | 20.161 | 20.983 | 21.023 | 415 / 455 |

All 4,032 operations passed after setup. The two OS releases ran on different physical hosts. Within a guest, the hook reached the first request earlier and session times were similar. A [previous matching 26.04 worker](../52582408362/26.04/minimal/) also passed 2,688 operations. Run `clients` to measure this staged setup.

## Jobs after logout

The [job test](logout.sh) starts a zlib build check and a separate command that intentionally exits with status 7, then disconnects the only SSH session for 31 seconds. Jobs wait 24 seconds before reporting results. On both [24.04](../52583429596/24.04/minimal/own.txt) and [26.04](../52583429596/26.04/minimal/own.txt), stock sessions lost the work. A missing unit reported status zero despite the absent output. With user lingering enabled, both retained the correct result, exit status, successful compression check, stdout and stderr. The first [journal-based check](https://github.com/imraghavojha/owndesk/actions/runs/52582836002) could not recover the expected user journal entry on 24.04. [The passing comparison](https://github.com/imraghavojha/owndesk/actions/runs/52583429596) used separate workspace logs on both releases. Run `logout` to repeat.

T3 OS already enables lingering for the login user. On a shared system it is an account-level decision. The [OwnDesk guide](https://github.com/imraghavojha/owndesk/blob/90f95e7104754bb21227f4a27b7170d4eb8173b0/docs/agents.md#keep-a-job-running-after-ssh-logout) makes it an explicit choice.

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

## How the client finds the tools

[Run 52593057203](https://github.com/imraghavojha/owndesk/actions/runs/52593057203) started 45 Codex CLI 0.180.0 sessions on each fresh [24.04](../52593057203/24.04/minimal/guidance.jsonl) and [26.04](../52593057203/26.04/minimal/guidance.jsonl) VM. From a subdirectory of a new Git repository, [the probe](guidance.py) directed the client's first request to a local endpoint and counted markers in the decoded body. The endpoint returned a canned reply. This checks discovery only. It measures neither whether a model follows the instructions nor task speed.

- Project instructions reached the model input once in all 90 sessions. Simply installing the tools on a plain guest left the shell guide out.
- A symlink from the account's `AGENTS.md` to the packaged guide loaded it once in all six trials, including custom `CODEX_HOME` and `--ignore-user-config`. Creating the link without force preserved existing files. `AGENTS.override.md` took precedence.
- [T3 OS's managed configuration](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/sbin/t3os-desktop-setup#L36-L54) made the upstream guide available in all 24 sessions with that layer. It superseded a developer instruction in user config. The system layer also made the OwnDesk guide available in 24 sessions. We changed these layers only inside the disposable guests.
- With the link, serialized first requests grew by 705–843 bytes relative to matched plain controls. The full T3 OS guide supplied via the command line added 3,514–3,583 bytes. It covers more functions including graphical sessions, networking and recovery. These are sizes after JSON reserialization, not wire bytes or token counts.

Select `discovery` in the [manual workflow](../.github/workflows/ci.yml) to reproduce the [layer setup](guidance.sh) at [cf80416](https://github.com/imraghavojha/owndesk/tree/cf8041626d14944e670fcad0270c00b1e661fa7d/boot).

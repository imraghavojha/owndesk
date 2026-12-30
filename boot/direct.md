# One Linux kernel per command

Keep the [prepared container](portable.md) for short trusted checks. The prototype starts a real Linux guest without SSH or cloud-init. It spends about a second more than a new container on a single C edit or source inspection. Both caught the same failure. There is no demonstrated need for another product launcher here.

[Run 52677292799](https://github.com/imraghavojha/owndesk/actions/runs/52677292799) used two GitHub-hosted x86-64 runners. [The builder](direct.sh) prepared the [OwnDesk container at 16d8ee5](https://github.com/imraghavojha/owndesk/blob/16d8ee5ede0a9f9cec9acf39aee1619fd17917c5/tools/Containerfile) with a compiled [zlib](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf) and a source tree just before a [T3 OS regression fix](https://github.com/pingdotgg/t3os/commit/ef47bd50154a4e56a5189a71fbbe90059a343e8f). Both runners used Ubuntu 24.04 inside both kinds of workers. Containers shared their host kernel. KVM used the corresponding runner distribution's generic kernel.

The prototype exported the image into ext4. It added a static BusyBox and [guest init](once.sh). [QEMU](runvm.sh) booted a fresh snapshot with two vCPUs, 256 MiB, a read-only task disk and separate output, error and exit-status channels. The worker dropped to UID 1000 before reading the job. Containers used two CPUs of quota, a 256 MiB limit, no capabilities and no new privileges. The VM budget also includes its kernel. Neither worker had external networking or a project mount on the host. These are different isolation boundaries.

| Completed work | [24.04 host](../52677292799/24.04/direct.jsonl) container | KVM 6.8 | [26.04 host](../52677292799/26.04/direct.jsonl) container | KVM 7.0 |
| --- | ---: | ---: | ---: | ---: |
| Search C, parse Python and query SQLite | 0.166 s | 1.131 s | 0.179 s | 1.165 s |
| Edit C and rebuild and test zlib | 0.250 s | 1.240 s | 0.272 s | 1.283 s |
| Four independent C changes at once | 0.598 s | 2.181 s | 0.566 s | 2.250 s |
| Apply fix and run 50 doctor tests | 1.223 s | 2.116 s | 1.137 s | 2.162 s |

Medians from four rounds, reversing order in the middle two. Each time includes startup, test execution, exit and teardown of the worker. The [driver](direct.py) compared stdout hashes and checked the result in each worker, including its changed string in the rebuilt archive. All 112 timed invocations passed. Both approaches on each host rejected the test-only regression. Each guest setup also returned 131,073 random bytes unchanged on stdout, an independent stderr marker and status 37 after a clean reset.

Image preparation and model inference are excluded. Preparing the guest from an existing image took another [10 s](../52677292799/24.04/host.txt) and [20 s](../52677292799/26.04/host.txt), including the kernel download. The sparse guest filesystem used 564–566 MB plus a 15–18 MB kernel. Docker's two storage drivers report different size conventions, so those values are omitted from the comparison.

A disposable guest could still be useful for work that specifically needs its own kernel. This proof buffers all output, expects an offline build and loses all changes on exit. For long interactive sessions, use the [persistent worker](templates.md). This experiment does not measure its performance or model quality.

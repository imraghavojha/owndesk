# Offline checks in prepared projects

A project can keep its installed tools and compiled files while each agent checks its patch in a fresh working directory. The [user guide](https://github.com/imraghavojha/owndesk/blob/16d8ee5ede0a9f9cec9acf39aee1619fd17917c5/docs/agents.md#test-a-patch-against-a-prepared-build) shows a copy and an optional container.

[Run 52674408956](https://github.com/imraghavojha/owndesk/actions/runs/52674408956) ran natively on four-core x86-64 and Arm64 GitHub runners. Each ran Ubuntu 24.04 with Docker 28.0.4 and overlay2. The [base image](Containerfile) runs as a regular user. There is no SSH, login session, desktop or agent client in the image.

The [workload](portable.py) submitted binary Git diffs against [zlib](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf). Concurrent workers each changed the same line to a different diagnostic. Tests checked the patch, built and ran the upstream test programs, checked all three success markers and looked for the new diagnostic in the library. The resulting patch had to match the input byte for byte. No mounts or network were available during checks. All 180 patch checks passed. Within each group of three methods the inputs were identical.

| Host | Workers | Build from source | Copy in a running container | Start a prepared container |
| --- | ---: | ---: | ---: | ---: |
| [x86-64](../52674408956/24.04/portable.jsonl) | 1 | 3.121 s | 0.337 s | 0.296 s |
| x86-64 | 4 | 9.264 s | 0.660 s | 0.650 s |
| [Arm64](../52674408956/24.04-arm/portable.jsonl) | 1 | 3.078 s | 0.260 s | 0.278 s |
| Arm64 | 4 | 5.965 s | 0.405 s | 0.457 s |

Each number is the median total elapsed time for six batches. Each of the six possible method orders ran once per batch size. The timer starts before dispatch and stops after all returned patches match. It includes a new container and its removal for both fresh-container methods. The copy method includes `docker exec` and `owndesk --copy` inside one already running container. Starting that container and deleting the individual copies are outside the timer. These costs exclude model time, editing and building images.

The [builder](portable.sh) took 24 s on [x86-64](../52674408956/24.04/host.txt) and 27 s on [Arm64](../52674408956/24.04-arm/host.txt) for the base. Preparing and checking the extra compiled layer cost about four seconds on both. Docker reported total image sizes of 485 and 509 MB respectively with the prepared project. Images share layers. The build used a fresh local Git history with a checked tree so the verifier could compare exact patches. The user guide's simpler archive has no Git metadata and applies the patch to files directly.

The advantage comes from retaining work that a correct incremental build can reuse. Changes to shared headers, dependencies or build rules can invalidate much more of it. Rerun from clean source when in doubt. Container creation costs also depend on the storage driver. The worker still shares the host kernel. This trial cannot rank operating systems or agent accuracy.

To reproduce the timing run, select `portable` in the [pinned workflow](https://github.com/imraghavojha/owndesk/blob/4884fad542c816914a9fed8ebe10e4d32c80a8b5/.github/workflows/ci.yml). The [separate command check](frompatch.sh) uses the shipped guide, a broken C edit, and a [real T3 OS repair](https://github.com/pingdotgg/t3os/commit/ef47bd50154a4e56a5189a71fbbe90059a343e8f) with a regression test. Run it with `frompatch`.

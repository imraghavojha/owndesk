# Reuse a prepared checkout

A private writable view helps most when an agent needs all the files and a prepared environment already exists. For one job, a sparse checkout with a shared store finished sooner than creating a seed first. For a small, relocatable build, an ordinary copy matched the overlay.

## TypeScript in a large repository

[One run](https://github.com/imraghavojha/owndesk/actions/runs/52618923094) used [the full T3 Code checkout](https://github.com/pingdotgg/t3code/tree/5a750d1a8cbf7911424c0d3515eadaba4a784d44) with 41,725 tracked paths. Each agent edits the same module and corresponding test, runs the upstream suite, then changes a documentation file with a session-specific value. The [driver](overlay.py) exports binary patches and independently reapplies them to fresh Git indexes. Every result must reproduce its staged tree, with different trees for different agents. The source and seed must remain clean. Each disk-backed overlay must reopen successfully in a separate process.

Medians over four balanced rounds on [Ubuntu 26.04](../52618923094/26.04/host.txt), four logical CPUs. Wall time includes the edit, tests, documentation and export. CPU time counts the full Linux service including sandboxed processes. Offline installs use an existing pnpm content store and skip lifecycle scripts. Disk is the increase in allocated space for Git metadata, the package store, outputs and remaining workspace files. The separate final column includes cleaning the workspaces. The fixture checks and independent patch application are outside both intervals.

| Four agents | Wall s | CPU s | Extra disk MiB | Wall through cleanup s |
| --- | ---: | ---: | ---: | ---: |
| Full Git worktrees, local layout | 15.007 | 44.524 | 2,466.4 | 40.561 |
| Sparse worktrees, shared layout | 7.802 | 27.831 | 313.7 | 8.004 |
| Disk-backed overlays | 6.687 | 24.408 | 35.4 | 6.820 |
| Temporary overlays | 6.644 | 24.194 | 0.063 | 6.647 |

The overlays also needed a shared seed costing **10.630 seconds, 10.208 CPU seconds and 765 MiB**. Across four temporary views the writable layer grew by 35.0 MiB on tmpfs as measured by each filesystem's free-space change before exit. Temporary views lose all unexported work on exit. Disk growth excludes that RAM. A full Git worktree's cleanup time includes `git worktree remove --force` for the disposable fixture. Removal was sequential. Long-lived worktrees can reuse those files and avoid paying that cost every time.

With one agent, the same four options took 7.560, 3.933, 3.368 and 3.193 seconds, respectively. The sparse configuration presents fewer files. See [scope expansion and restoration](scoped.md). Both overlay modes keep the complete source visible. Timing a prepared view against an unprepared checkout measures all the work reuse avoids. It cannot isolate the filesystem's contribution.

[Raw run](../52618923094/26.04/overlay.jsonl) and [first run](../52617417805/26.04/overlay.jsonl) on [another host](../52617417805/26.04/host.txt) include 168 individual workspaces, 33,264 passing checks and eight deliberate failures before the repair. All eight four-agent rounds favored the temporary view over the sparse configuration. The first run produced all 36 trials plus a seed row. Its [workflow](https://github.com/imraghavojha/owndesk/actions/runs/52617417805) failed by expecting 36 records in total. The repeat fixed the count. The original [pilot](../52615443859/26.04/overlay.jsonl) had an incomplete CPU counter for Bubblewrap, so its CPU figures are excluded.

## Small native builds

[Another trial](https://github.com/imraghavojha/owndesk/actions/runs/52618626352) compared fresh and prepared builds of [zlib](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf). A new agent runs a probe against the old library, changes a diagnostic, runs static, shared and 64-bit tests, checks the changed diagnostic and round-trips the archive through compression. Each agent renames, deletes and stages files, adds a symlink and creates different binary content. Independent patch application checks names, content, modes and complete trees. The [driver](views.py) verifies original inputs and checks nonzero and signal exits for the temporary view.

| Four agents | Build from source s | Copy a prepared tree s | Temporary view s | One-time preparation s |
| --- | ---: | ---: | ---: | ---: |
| [Ubuntu 24.04](../52618626352/24.04/views.jsonl) | 6.217 | 0.411 | unavailable | 5.099 |
| [Ubuntu 26.04](../52618626352/26.04/views.jsonl) | 6.633 | 0.466 | 0.479 | 5.585 |

Six rounds per size and method, one or four simultaneous edits. All 150 exports reconstructed the expected Git trees. On [24.04](../52618626352/24.04/host.txt), Bubblewrap 0.9.0 lacked the needed options. On [26.04](../52618626352/26.04/host.txt), Bubblewrap 0.11.1 ran the [example](scratch.sh). A copy of the prepared directory used about 8 MiB per workspace. A single fresh run on 26.04 took 4.657 seconds, less than the time to prepare the reusable build alone.

## When this works

* Use an independent, stationary source. [OverlayFS](https://docs.kernel.org/filesystems/overlayfs.html#changes-to-underlying-filesystems) requires lower files to remain unchanged while mounted. A repository that someone else can edit is unsuitable.
* For a trusted, relocatable, self-contained tree an ordinary `cp -a --reflink=auto` avoids a service or mount. A linked worktree's Git file points elsewhere. Virtual environments and build caches can embed absolute paths. Copying those can redirect writes or select stale binaries.
* The [temporary example](scratch.sh) runs trusted checks offline. It exposes the host filesystem read-only and inherits environment variables. It does not protect confidential data from untrusted code. The TypeScript fixture binds a narrower set of paths. Neither method gives a remote agent permission to bypass the client's own sandbox.
* Reproduce with [`views`](https://github.com/imraghavojha/owndesk/blob/c4b25dad49a1d6c9b7ffa1b132902f3ed091b00f/.github/workflows/ci.yml) and [`copies`](https://github.com/imraghavojha/owndesk/blob/eb5a2de8245580e89be50b5cf6d2713404299e65/.github/workflows/ci.yml). These compare strategies on the same hosts. They do not time a human or model deciding what to change.

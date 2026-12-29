# Native builds in new paths

[Run 52574435773](https://github.com/imraghavojha/owndesk/actions/runs/52574435773) verified **72 builds** in two toolchains. This measures [ccache](https://ccache.dev/manual/4.10.html#_compiling_in_different_directories), available on either OS. It is not a direct OS comparison.

Each worker built [zlib 1.3](https://github.com/madler/zlib/tree/09155eaa2f9270dc4ed1fa13e2b4b2613e6e4851) and [1.3.1](https://github.com/madler/zlib/tree/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf) with the upstream configure script and Make. It also built [fmt 11.1.4](https://github.com/fmtlib/fmt/tree/123913715afeb8a437e6388b4473fcc4753e1c9a) and [11.2.0](https://github.com/fmtlib/fmt/tree/40626af88bd7df9a5fb80be7b25ac85b122d6c21) with CMake, Ninja, Release mode and the `format-test` target. Each build used up to two jobs. The [driver](build.py) ran in a service with private networking.

- **Plain** uses GCC or G++ directly.
- **Default** uses `CC="ccache gcc"` for zlib and `CMAKE_CXX_COMPILER_LAUNCHER=ccache` for fmt.
- **Root** adds `CCACHE_BASEDIR` pointing to the current workspace, which contains the source and build directories. Each new workspace has a different absolute path but the same layout.

The two cache configurations start with independent empty caches. Each project uses the older release twice, the newer release twice, then the older and newer releases once each. Every round creates fresh trees at a new path. Within a round each mode sees the same absolute path, after removing the previous tree. Order rotates through all six permutations. We checked identical passing test counts per revision, 4,824 checks in total. For zlib we also verified a byte-for-byte compression round trip on each build.

## Measurements

The first three timing columns show the initial build, the first build after changing upstream versions, and the median of four builds of already seen versions. Total includes all six, including both first builds. Wall and CPU timing include configure, build and tests. They exclude source copying, removing the tree, stats, hashing and the extra compression round trip. Cache size is the final directory's allocated space. The comparison executable was `minigzip` or `format-test`.

| OS | Project | Mode | Cold s | Change s | Repeat s | Total s | CPU s | Hits / misses | Binary matches plain | Cache MiB |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [24.04](../52574435773/24.04/host.txt) | [zlib](../52574435773/24.04/build.jsonl) | plain | 14.693 | 2.162 | 2.171 | 25.54 | 24.61 | — | — | 0 |
| [24.04](../52574435773/24.04/host.txt) | [zlib](../52574435773/24.04/build.jsonl) | default | 2.505 | 2.518 | 0.46 | 6.86 | 11.59 | 136 / 128 | 6/6 | 8.63 |
| [24.04](../52574435773/24.04/host.txt) | [zlib](../52574435773/24.04/build.jsonl) | root | 2.502 | 2.518 | 0.459 | 6.86 | 11.56 | 136 / 128 | 6/6 | 8.66 |
| [24.04](../52574435773/24.04/host.txt) | [fmt](../52574435773/24.04/build.jsonl) | plain | 18.896 | 16.04 | 15.985 | 98.95 | 154.03 | — | — | 0 |
| [24.04](../52574435773/24.04/host.txt) | [fmt](../52574435773/24.04/build.jsonl) | default | 16.47 | 16.424 | 16.574 | 99 | 157.94 | 5 / 55 | 6/6 | 12.07 |
| [24.04](../52574435773/24.04/host.txt) | [fmt](../52574435773/24.04/build.jsonl) | root | 16.49 | 16.034 | 0.477 | 34.43 | 47.31 | 45 / 15 | 0/6 | 7.82 |
| [26.04](../52574435773/26.04/host.txt) | [zlib](../52574435773/26.04/build.jsonl) | plain | 12.398 | 2.67 | 2.622 | 25.61 | 29.62 | — | — | 0 |
| [26.04](../52574435773/26.04/host.txt) | [zlib](../52574435773/26.04/build.jsonl) | default | 3.446 | 3.09 | 0.723 | 10.87 | 14.95 | 136 / 128 | 6/6 | 8.63 |
| [26.04](../52574435773/26.04/host.txt) | [zlib](../52574435773/26.04/build.jsonl) | root | 3.149 | 3.009 | 0.717 | 9.43 | 14.5 | 136 / 128 | 6/6 | 8.67 |
| [26.04](../52574435773/26.04/host.txt) | [fmt](../52574435773/26.04/build.jsonl) | plain | 21.578 | 18.951 | 19.278 | 117.88 | 164.67 | — | — | 0 |
| [26.04](../52574435773/26.04/host.txt) | [fmt](../52574435773/26.04/build.jsonl) | default | 20.819 | 19.676 | 20.159 | 120.77 | 171.27 | 5 / 55 | 6/6 | 12.33 |
| [26.04](../52574435773/26.04/host.txt) | [fmt](../52574435773/26.04/build.jsonl) | root | 20.398 | 16.931 | 0.608 | 39.75 | 51.59 | 45 / 15 | 0/6 | 7.86 |

**The first zlib control on both hosts had high wall time relative to CPU.** Do not use the raw six-build totals to claim a zlib speedup. The four repeat rounds took about 2.2–2.6 s without caching and 0.5–0.7 s with caching. The first build of the newer zlib revision was slower with caching.

For fmt, the default launcher rarely hit. The root setting cut total time by about 65–66% and total CPU by about 69%, while cutting very little off the first build of each version. Different projects see different invalidation patterns.

## Output differences

Default cache binaries matched the corresponding plain build every time. All 12 fmt builds with the root setting differed from plain. Repeated root builds of a given revision on the same worker were byte-identical, and switching revisions changed the binary. This does not establish reproducible builds in general.

A separate Codex cloud worker used Debian, GCC 14.2.0, Ninja 1.12.1, CMake 3.31.6 and ccache 4.11.2 on memory-backed storage. Eight builds of the same fmt 11.2.0 release passed 131 checks each. With a shared ancestor as the base directory, 14 of 14 repeat compilations hit. With the default launcher, 0 of 14 did. Two plain configure/build/test repeats averaged 28.26 s, default 30.80 s and adjusted 0.59 s. The worker found absolute source filenames in plain builds and `../src/test/format-test.cc` with the base directory setting. The worker returned a summary. The machine-readable observations linked above come from the hosted replication.

Use the setting only in trusted builds where relative diagnostics and a change in embedded paths are acceptable. Keep absolute paths when tools depend on them. The profile leaves both cache settings alone.

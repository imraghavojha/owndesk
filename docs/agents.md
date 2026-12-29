# Working with agents

## Parallel worktrees

Keep worktrees and package caches on the same filesystem so package managers can link files. Give each agent its own writable checkout. Leave Git's worker count unset unless you measure a benefit for your workload. In [756 verified checkouts](https://github.com/imraghavojha/owndesk/tree/efb49f2bb55ce65401e315f23ca45f15d58d45fe/checkout), automatic workers helped a single checkout and slowed four simultaneous checkouts on both four-CPU hosts.

For repeated installs in mutually trusted pnpm 12 worktrees, try the [experimental global virtual store](https://pnpm.io/global-virtual-store) on a fresh checkout. This example assumes the packages are cached and the project can skip install scripts.

```sh
pnpm --config.virtual-store-type=global install --offline --frozen-lockfile --ignore-scripts
```

Run the project's normal checks. Dependencies are shared writable files, and some tools expect a local module layout. [T3 Code and Vue trials](https://github.com/imraghavojha/owndesk/tree/efb49f2bb55ce65401e315f23ca45f15d58d45fe/dependencies) used more disk on the first install and 85–87% less additional space on repeat installs. Concurrent Vue tests failed once with each store. Serial verification passed on another worker.

Group related reads in the regular shell. [Matched replays](https://github.com/imraghavojha/owndesk/tree/fb684319c13e589183dd2144c4ba000a21d1a950/shared) found most of the improvement came from fewer requests. [Four test suites](https://github.com/imraghavojha/owndesk/tree/34cda4bd5ffe72eee031b09c03691ab4c3f35e8b/checks) already ran concurrently through native Codex calls. Use `agent-check` when you want less output or a lower worker limit.

### Reuse dependencies across trusted checkouts

For a Python project that runs from `src` with a pinned test requirements file, [a cached test environment](https://github.com/imraghavojha/owndesk/tree/f695f54d706b992c1d4d996d94545e527598fbbd/dependencies#python-test-environments) can skip creating and syncing a virtualenv per checkout. Use the project's usual setup when it requires an editable install or a managed environment.

```sh
PYTHONPATH=src uv run --isolated --no-project --with-requirements requirements-dev.txt python -m pytest -q
```

For repeated C++ builds with the same directory layout, try [ccache with a workspace base directory](https://github.com/imraghavojha/owndesk/blob/f695f54d706b992c1d4d996d94545e527598fbbd/dependencies/build.md). Start in a fresh checkout with ccache and CMake installed.

```sh
(
  export CCACHE_BASEDIR="$PWD" CMAKE_CXX_COMPILER_LAUNCHER=ccache
  cmake -S . -B build && cmake --build build -j 2
)
```

This can change paths embedded in the binary, including `__FILE__`. Check the results before adopting it. The first build of a new revision may see little benefit.

## Keep a job running after SSH logout

On a dedicated Ubuntu VM, enable lingering once for the account running the jobs. This starts its user manager at boot and keeps it running after logout. Skip this on accounts where services should end at logout.

```sh
sudo loginctl enable-linger "$USER"
```

From your project, give each job a unique unit name and log. This example runs `make test` in the current directory with your PATH.

```sh
systemd-run --user -d -E PATH --expand-environment=no --unit=project-test \
  --service-type=exec --remain-after-exit \
  -p "StandardOutput=append:$PWD/test.log" -p StandardError=inherit -- make test
```

After reconnecting, return to the project directory and read the result and log.

```sh
systemctl --user show project-test.service -p LoadState,SubState,Result,ExecMainStatus
tail -n 30 test.log
```

Only count success when the unit is loaded, the substate is `exited`, the result is `success` and the exit status is zero. A missing unit can also show status zero. Release a finished unit with `systemctl --user stop project-test.service` or clear a failure with `systemctl --user reset-failed project-test.service`. To turn off lingering later, use `sudo loginctl disable-linger "$USER"`.

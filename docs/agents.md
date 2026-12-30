# Working with agents

## Work from a prepared clone

Use a dedicated standalone Git clone. Check which files the build generates with `git status --short`. Keep this directory unchanged and choose a new work directory outside it for each task. Reopen a given workspace from the same clone, with the same option, one command at a time.

**Use a copy for agents that run sandboxed commands.** Ubuntu's AppArmor policy can block an agent's sandbox inside another Bubblewrap process. A regular copy lets the client start its own sandbox. It also works on systems without OverlayFS.

```sh
owndesk --copy ../fix codex
owndesk --copy ../fix git status --short
owndesk --copy ../fix agent-check 'git diff --check' 'python -m pytest -q'
```

The first run copies everything, including ignored files and the Git directory. Later runs reuse `../fix/repo`. Prepare only dependencies that work at a new path. Absolute symlinks, installed Python scripts and some build caches can point back to the original clone. For those projects, start with a clean clone and run the setup commands in each new workspace. Do this once per worker.

**Use a writable view for path-sensitive builds and checks.** Omit `--copy` on a Linux host with unprivileged user namespaces, OverlayFS and [Bubblewrap overlay support](https://manpages.debian.org/trixie/bubblewrap/bwrap.1.en.html) as in Ubuntu 26.04. The whole project appears at its original path. Only writes take up additional workspace disk. The mount goes away at exit and the edits remain available through `owndesk`.

```sh
owndesk ../build make test
owndesk ../build git status --short
```

Keep the workspace on ext4 or XFS. Never edit, move or update the source underneath a view. The path and starting commit are checked on resume but other changes can invalidate the [OverlayFS state](https://docs.kernel.org/filesystems/overlayfs.html). If `git mv` reports a cross-device error on an inherited directory, use `mv src lib && git add -A -- src lib` with the appropriate paths.

Each workspace sets `TMPDIR` to its own `tmp` directory. Keep the work path short for tools that create Unix sockets there. Tools that write directly to `/tmp` still share it.

These workflows share the account, network and files outside the work directory and project. User services see the host filesystem. For a [named job](#keep-a-job-running-after-ssh-logout), start the whole workspace from the host with `owndesk-job start build -- owndesk ../build make`.

### Hand off a change

From the working checkout, name the files you want to send and the checks to run. This works inside a sandbox that protects `.git`. The resulting patch contains the current contents of those files compared with `HEAD`, including new files and deletions. Leave unrelated edits out of the named files.

```sh
agent-check --files src/api.py tests/test_api.py -- -v \
  'git diff --cached --check' 'PYTHONPATH=src python -m pytest -q tests/test_api.py' > api.patch
```

Run the checks against the temporary checkout. A Python editable install or an absolute `PYTHONPATH` can load the original working copy and pass a test with a broken patch. These examples use `PYTHONPATH=src` for a project with packages under `src/`. Use `PYTHONPATH=.` for packages at the repository root. For compiled packages, build the changed code in the check.

For staged changes or a series of commits, use `--patch` instead. Review `git status` and stage your files. Run this from the prepared clone, replacing the example tests with the project's own. For a writable view, omit `--copy`.

```sh
owndesk --copy ../fix agent-check --patch "$(git rev-parse HEAD)" \
  'git diff --cached --check' 'PYTHONPATH=src python -m pytest -q' > ../fix.patch
```

Both commands apply the proposed patch to a temporary local clone and compare its Git tree to the intended result before testing it. With `--patch`, only committed and staged changes since the given base count. Include any required setup in the check that needs it. Only trusted checks should run here. The clone borrows Git objects and uses the same account and environment.

Diagnostics go to stderr. `-v` includes the last 4 KiB from each successful check so you can read the test summary without rerunning it. An empty change or failed check exits nonzero without printing a patch. On success, review the patch before applying it in the receiving checkout with `git apply --index ../fix.patch`. To use the same check from any Git project, run `agent-check --patch HEAD 'make test' > ../change.patch` after staging your edits.

Remove the work directory only after saving the work. Deleting it discards the task's commits, edits and untracked files.

### Check several agents together

Give the agents the same starting commit. Have each run its focused tests and stage its files. From the unchanged starting clone, export their changes. Include the base revision so commits in a worker count too.

```sh
base=$(git rev-parse HEAD)
owndesk --copy ../api git diff --cached --binary "$base" > ../api.patch
owndesk --copy ../client git diff --cached --binary "$base" > ../client.patch
```

Review the inputs, then run the expensive suite once on the combination. In the receiving checkout, use the same starting commit as `HEAD`.

```sh
agent-check --combine ../api.patch ../client.patch -- \
  'git diff --cached --check' 'PYTHONPATH=src python -m pytest -q' > ../combined.patch
```

OwnDesk uses `git apply --3way` in a private clone, in the supplied order. Review overlapping edits and deletions because Git can resolve them differently from a branch merge. A conflict or failed check stops the handoff and leaves the output empty. Resolve conflicts in the workers and try again. Local staged and unstaged edits in the receiving checkout are excluded. Review the result before applying it to a clean checkout with `git apply --index ../combined.patch`.

### Check a patch over SSH

With a checkout of the same starting commit on a worker, you can send a patch, check it and get the verified version back in one SSH call. `--combine -` reads a patch from stdin. The other checkout's edits stay in place. From a [worker directory](#give-each-agent-a-linux-vm), run

```sh
ssh -F ssh.conf worker 'cd /work/app && agent-check --combine - -- "make test"' \
  < change.patch > checked.patch
```

Check the SSH exit status before using the result. A failed check leaves the output empty. Diagnostics go to stderr.

## Test a patch against a prepared build

For repeated checks, start each run from the same prepared commit. Keep the agent and its credentials outside the build. Run these examples on the host for trusted projects. Use a clean build after changing dependencies or build configuration, or if the build system can miss stale outputs.

**With a local build**, use a dedicated clone with the build already in place. Start at the clone root. Choose a fresh directory for each patch.

```sh
owndesk --copy ../check-1 bash -ec \
  'git diff --exit-code HEAD && git apply && agent-check "make -C build test"' < change.patch
```

The command rejects edits to tracked files. The copy includes ignored and untracked files, including dependencies and build products. Omit `--copy` for a [writable view](#work-from-a-prepared-clone) at the original path.

**With Docker**, each test can start from a fresh image layer and use the original build path. From the OwnDesk checkout, build a base with Git, C/C++, Python, SQLite, ripgrep and the shell tools. It runs as the unprivileged `ubuntu` user in `/work`. It has no desktop, SSH or systemd. Use `owndesk --copy` or `--worktree` for checkouts inside it.

```sh
git archive HEAD tools/Containerfile LICENSE bin | docker build -t owndesk -f tools/Containerfile -
```

In the project, prepare a build once. Adapt the last line to your build system. This example adds a local, untracked `Containerfile.check` to an archive of the current commit.

```sh
cat > Containerfile.check <<'EOF'
FROM owndesk
COPY --chown=ubuntu:ubuntu . .
RUN mkdir build && cd build && ../configure && make -j2
EOF
base=$(git rev-parse HEAD)
git archive --add-file=Containerfile.check "$base" | docker build -t "checks:$base" -f Containerfile.check -
```

Send the edit over stdin. No host mounts, socket or credentials are needed inside the container.

```sh
docker run --rm -i --network none "checks:$base" bash -ec \
  'git apply && agent-check "make -C build test"' < change.patch
```

Use a patch for that base. For example, run `git diff --binary "$base" -- src > change.patch` after editing tracked files in `src`. Stage new files to include them. The archive omits the Git directory, submodule contents and other untracked files. Omit `--rm` if you need to copy logs out after a failure. Containers share the host kernel. Use [a VM](#give-each-agent-a-linux-vm) for a separate kernel.

## Parallel worktrees

Keep worktrees and package caches on the same filesystem so package managers can link files. Give each agent its own writable checkout. Leave Git's worker count unset unless you measure a benefit for your workload. In [756 verified checkouts](https://github.com/imraghavojha/owndesk/tree/efb49f2bb55ce65401e315f23ca45f15d58d45fe/checkout), automatic workers helped a single checkout and slowed four simultaneous checkouts on both four-CPU hosts.

If you know which directories a job needs, [a sparse worktree](https://github.com/imraghavojha/owndesk/blob/ae9c0f221ad45b609b9ee79eaa5258e8ec73bd1d/dependencies/scoped.md) can skip most files in a large repository. Run from the root of a regular or linked checkout. Replace `packages` and `scripts` with the directories you need. Run this setup on the host before starting the sandboxed client.

```sh
owndesk --worktree ../job packages scripts
cd ../job
codex
```

This creates a normal Git worktree at the current commit with a detached HEAD. Each worker has its own index and files. They share Git objects and refs. Local edits and installed dependencies stay in the original checkout. To resume, use `cd ../job`. To keep commits, create a branch with `git switch -c my-fix`. Once you have saved the work, run `git worktree remove ../job` from the original checkout.

OwnDesk coordinates concurrent starts while Git registers the worktrees. Git enables worktree-specific configuration in the repository. A normal index lets Git read status inside sandboxes that protect the index from writes. Use `git grep -nF needle HEAD --` to search the whole commit. Add a missing directory with `git sparse-checkout add docs` or restore the full tree with `git sparse-checkout disable`. Start with a full checkout if the work needs most of the repository.

### Start from unfinished edits

For a task with known inputs, `--snapshot` gives the agent a small, independent Git repository. It starts with the current contents of the tracked files you select, including your unstaged edits. When the agent changes the same file, its patch contains only the difference from that starting point.

```sh
owndesk --snapshot ../fix pyproject.toml src tests
cd ../fix
codex
```

Include project instructions, build configuration, tests and any `.gitattributes` files that control line endings or encodings. Stage additions and deletions first. Leave the selected files unchanged during setup. The snapshot has one local commit and no remote. It excludes untracked files such as installed dependencies. Use a normal checkout for submodules or history. Keep the agent’s sandbox enabled.

Ask the agent to [hand off its change](#hand-off-a-change) as `fix.patch` inside the new repo. Back in the original project, review the patch and apply it to the working files, leaving the index intact.

```sh
git apply --check ../fix/fix.patch && git apply ../fix/fix.patch
```

For several agents, create their snapshots from the same starting files. [Combine their patches](#check-several-agents-together) inside one of those snapshots before applying the result in the original project. The original HEAD lacks your unfinished edits. Run the project’s checks again after applying the patch.

### Check a small part of a large repository

When the test only needs specific directories, use `--scope` before `--files`, `--patch` or `--combine`. Repeat it for each directory, relative to the repository root. This example uses an explicit test so missing tests cause an error.

```sh
agent-check --scope src --scope tests --files src/api.py tests/test_api.py -- \
  'PYTHONPATH=src python -m pytest -q tests/test_api.py' > ../api.patch
```

The test checkout uses Git's cone mode, which also includes files in parent directories. Scope limits the files unpacked for tests. The patch still includes the entire selected change and OwnDesk verifies the full Git tree. Run without `--scope` for repository-wide checks. Automatic test discovery can skip tests in absent directories.

### Share dependencies between worktrees

For repeated installs in mutually trusted pnpm 12 worktrees, try the [experimental global virtual store](https://pnpm.io/global-virtual-store) on a fresh checkout. This example assumes the packages are cached and the project can skip install scripts.

```sh
pnpm --config.virtual-store-type=global install --offline --frozen-lockfile --ignore-scripts
```

Run the project's normal checks. Dependencies are shared writable files, and some tools expect a local module layout. [T3 Code and Vue trials](https://github.com/imraghavojha/owndesk/tree/efb49f2bb55ce65401e315f23ca45f15d58d45fe/dependencies) used more disk on the first install and 85–87% less additional space on repeat installs. Concurrent Vue tests failed once with each store. Serial verification passed on another worker.

Group related reads in the regular shell. [Matched replays](https://github.com/imraghavojha/owndesk/tree/fb684319c13e589183dd2144c4ba000a21d1a950/shared) found most of the improvement came from fewer requests. [Four test suites](https://github.com/imraghavojha/owndesk/tree/34cda4bd5ffe72eee031b09c03691ab4c3f35e8b/checks) already ran concurrently through native Codex calls. Use `agent-check` when you want less output or a lower worker limit.

### Run integration tests that bind the same port

Prefer a port assigned by the operating system when the test server supports it. For a suite that requires a fixed port and only uses loopback, run each server and its client in the same private network namespace. From a trusted Linux shell with Bubblewrap and unprivileged user namespaces, for example, run two projects that both expect port 8000.

```sh
agent-check 'cd api && bwrap --unshare-net --dev-bind / / -- ./test-server' \
            'cd web && bwrap --unshare-net --dev-bind / / -- ./test-server'
```

This shares the host filesystem and devices. It isolates only the network. The tests cannot use the host network or download dependencies. Run this from the host when starting trusted jobs. A client sandbox may disallow creating another namespace.

### Queue large builds when memory is tight

Several agents can each follow a two-worker limit and still run eight compilers at once. On Linux, prefix each competing build with the same advisory lock. This example shares one lock across linked worktrees of one repository.

```sh
flock "$(git rev-parse --git-common-dir)" cmake --build build -j 2
```

Only callers using the lock wait. Git, searches and ordinary commands keep running. For separate projects on one account, use a shared path such as `"$XDG_RUNTIME_DIR/build.lock"` in a systemd login session.

With four [memory-constrained builds](https://github.com/imraghavojha/owndesk/blob/0c1e3876f48755ee9d09f040f2da06c269e2f2ea/scheduling/memory.md), the queue avoided swapping and cut total time by 39–50%. When memory is plentiful, queuing [short tests](https://github.com/imraghavojha/owndesk/blob/0c1e3876f48755ee9d09f040f2da06c269e2f2ea/dependencies/suites.md) can make the batch take longer.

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

This can change paths embedded in the binary, including `__FILE__`. Check the results before adopting it. If several agents start with an empty cache and similar edits, [let one build populate the cache](https://github.com/imraghavojha/owndesk/blob/ae9c0f221ad45b609b9ee79eaa5258e8ec73bd1d/dependencies/reuse.md) before starting the other builds together. Skip the wait when the cache is warm.

## Investigate a failed check

When a check fails with more than 4 KiB of output, `agent-check` prints the tail and a path to the complete log. Search that file for the first error before repeating the command. The tail alone missed the [complete diagnostic in 393 of 794 historical failures](https://github.com/imraghavojha/owndesk/blob/ae9c0f221ad45b609b9ee79eaa5258e8ec73bd1d/checks/diagnostics.md).

Long failure logs can contain sensitive data. They stay in a private temporary directory until you remove them or the system clears it. To manage their lifetime, set `TMPDIR` to a private directory for the task. Successful checks and short failures leave no logs.

## Keep a job running after SSH logout

Named jobs run in systemd's `background.slice`. This gives interactive work more CPU during contention on hosts with the standard CPU weights. It leaves spare cores available to the job. Run latency-sensitive commands directly.

New VMs made by `tools/worker.sh` enable [user lingering](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html) for `ubuntu`. The user manager starts at boot and keeps jobs and their results available after SSH logout. Transient jobs end when the VM stops.

On other systemd hosts, including older workers and VMs using only `tools/cloud-init.sh`, enable lingering once for the account if its services should survive logout.

```sh
sudo loginctl enable-linger "$USER"
```

From your project, give each job a unique name. On a host with a systemd user session, `owndesk-job` runs a command as your login user with the current directory and PATH. The service has your user account's permissions. Use it for trusted work in a regular login shell. Keep sandboxed commands in the sandbox.

```sh
owndesk-job start project-test -- make test
```

After reconnecting, run

```sh
owndesk-job status project-test --wait 60
owndesk-job logs project-test
```

To collect multiple jobs in one call, run `owndesk-job status project-test lint docs --wait 60`. The timeout applies to the entire group. Each result includes the service name and command exit status. Omit `--wait 60` to check immediately.

Status 0 means every job succeeded. If any job is still running when the wait ends, the command returns 124. Otherwise a missing or failed job returns 1. A terminated job may show `Result=success` and a signal number, so the helper also checks `ExecMainStatus`.

The logs command prints the last 4 KiB. Start prints the full log path. When finished, run `owndesk-job clean project-test` to remove the job and its log. Cleaning a running job stops it. To turn off lingering later, use `sudo loginctl disable-linger "$USER"`.

## Give each agent a Linux VM

Use this when a sandboxed client needs a project at a fixed path or its own OS. Projects live on a separate disk at `/work`. A new VM can start with the same Python virtualenv, compiled files and Git checkout. Its system disk, user home and SSH keys are fresh.

Use an x86-64 Linux host with KVM access, QEMU, `qemu-img`, `genisoimage`, OpenSSH and `mkfs.ext4`. On Ubuntu the packages include `qemu-system-x86 qemu-utils genisoimage openssh-client e2fsprogs curl gpgv ubuntu-keyring`. Run as your normal user. The host needs access to Ubuntu mirrors. The guest needs them to install any missing packages.

From the OwnDesk checkout, download [Ubuntu Minimal](https://cloud-images.ubuntu.com/minimal/releases/) 24.04 or 26.04 amd64. The first command checks the Ubuntu signature and image digest. Run it once. You can substitute a verified, never-booted qcow2 image or [prepare the packages once](#prepare-a-base-for-repeated-vm-launches). Keep the image read-only at a fixed path.

Create a worker on a free loopback port and start it in the foreground.

```bash
tools/ubuntu.sh 26.04 ../ubuntu
ubuntu=../ubuntu/base.qcow2
tools/worker.sh "$ubuntu" ../seed 2222
../seed/start
```

From another terminal in the OwnDesk checkout, enter the worker directory. QEMU writes the serial console to `boot.log`. Once SSH is listening, wait for installation and verify the project mount before logging in.

```sh
cd ../seed
tail -n 20 boot.log
ssh -F ssh.conf worker 'cloud-init status --wait && mountpoint -q /work && test -w /work' &&
  ssh -F ssh.conf worker
```

Run the SSH commands from the worker's private directory. [OpenSSH](https://man.openbsd.org/ssh_config#ControlPersist) reuses the authenticated connection for up to 60 seconds after its last session closes. Each command still starts a new shell. For a fresh connection, use `ssh -S none -F ssh.conf worker`.

Inside the VM, set up a trusted project under `/work`. Keep credentials, personal configuration and login sessions out of that disk. Everything on it, including ignored files and Git remotes, will be visible to each worker.

```sh
cd /work
git clone https://github.com/pallets/flask.git
cd flask
python -m venv .venv
.venv/bin/pip install -e . pytest
```

Never sign in on the seed. Stop the seed VM cleanly after setup. With QEMU stopped, make the project disk read-only. From the OwnDesk checkout on the host, use a different directory and port for each worker.

```bash
chmod 400 ../seed/project.qcow2
tools/worker.sh "$ubuntu" ../fix 2223 ../seed/project.qcow2
tools/worker.sh "$ubuntu" ../review 2224 ../seed/project.qcow2
../fix/start
```

Run `../review/start` separately. Connect from each worker's directory as above. The project is still at `/work/flask`. Use the same Ubuntu release and system dependencies as the seed. New workers inherit only the project disk.

If you [included Codex in the base](#prepare-a-base-for-repeated-vm-launches), start it in each worker and sign in there. Each home directory is private to that worker. Otherwise install your preferred client in the worker.

```sh
cd /work/flask
codex
```

Restart the same worker with its `start` script to keep its edits. Each defaults to two virtual CPUs, 3 GiB RAM and two sparse 16 GiB disks. Set `CPUS` and `MEMORY` on `start` to change the first two. Keep the generated directories private. Never modify, move or delete either backing image while any worker depends on it. Keep the seed stopped.

## Prepare a base for repeated VM launches

When starting many workers, install the coding packages once. Use a Linux builder with the [worker prerequisites](#give-each-agent-a-linux-vm), `virt-customize` and `virt-sparsify` from `guestfs-tools`. Check that `libguestfs-test-tool` works as the builder user and that the appliance can reach the Ubuntu mirrors. Run from the OwnDesk checkout with a new directory.

```sh
tools/ubuntu.sh --prepare 26.04 ../prepared
tools/worker.sh ../prepared/base.qcow2 ../agent 2222
../agent/start
```

To include an agent client, use this command in place of the first line above. The optional final argument names a setup script. [`virt-customize`](https://libguestfs.org/virt-customize.1.html) runs it once as root inside the unbooted guest after installing the packages.

```sh
tools/ubuntu.sh --prepare 26.04 ../prepared tools/codex.sh
```

[This example](../tools/codex.sh) verifies and unpacks [Codex 0.180.0](https://github.com/openai/codex/releases/tag/rust-v0.180.0) into `/opt/codex`. The `codex` command and [shell instructions](../AGENTS.md#shell-and-code) are ready on first login. It needs network access during the build. Sign-in and hosted inference need network access afterward. Leave credentials and project files out of the shared OS image. To use another client or language runtime, pass your own trusted setup script.

The builder installs packages in an unbooted overlay. It resets the machine ID, sparsifies the filesystem, compresses the disk, then compares it with the uncompressed overlay. If all required packages are installed, new workers skip APT on first boot. Rebuild the base regularly to pick up updates. A prepared image takes longer to build and has a larger shared base. The [worker disks are smaller](https://github.com/imraghavojha/owndesk/blob/4ad185d48831accdb8df2d5897ef0f5ff1c989e6/boot/templates.md). When updating the base, use a new directory and leave the old base in place until all its workers are retired.

## Build on the full T3 OS installer

For a dedicated PC, use the [T3 OS 0.0.8 release](https://github.com/pingdotgg/t3os/releases/tag/v0.0.8) with OwnDesk’s shell tools. From the OwnDesk checkout, choose a new directory outside the project.

```sh
tools/t3os.sh ~/t3os
```

This downloads the pinned release, verifies its SHA-256 and prepares a local installer tree. It adds the tools to `/usr/local/bin` in the image and appends the shell guide to the instructions that T3 OS gives Codex and Claude. The upstream installer handles storage, agents, development tools, networking and the T3 OS desktop. OwnDesk’s own desktop stays optional.

**Use a spare machine.** The script only prepares files. The T3 OS installer can erase a disk and grants the agent account passwordless sudo. Review [T3 OS security](https://github.com/pingdotgg/t3os/blob/v0.0.8/docs/security.md) and keep the built image private because it contains host keys.

Follow the [setup guide](https://github.com/pingdotgg/t3os/blob/v0.0.8/docs/setup-by-hand.md) in `~/t3os`. In step 1, install the prerequisites, skip the download and extraction, then run `cd ~/t3os` and check your SSH key. Set `T3OS_INSTALL_PING=0` in the build settings to turn off the upstream installation ping.

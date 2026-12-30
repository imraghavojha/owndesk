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

Review `git status` and stage the files you intend to send. Run this from the prepared clone, replacing the example tests with the project's own. For a writable view, omit `--copy`.

```sh
owndesk --copy ../fix agent-check --patch "$(git rev-parse HEAD)" \
  'git diff --cached --check' 'python -m pytest -q' > ../fix.patch
```

This applies committed and staged changes since the given base to a temporary local clone, compares the resulting Git tree to the staged tree and runs the checks there. Unstaged edits, ignored files and untracked helpers stay behind. Include any required setup in the check that needs it. Only trusted checks should run here. The clone borrows Git objects and uses the same account and environment.

Diagnostics go to stderr. An empty change or failed check exits nonzero without printing a patch. On success, review the patch before applying it in the receiving checkout with `git apply --index ../fix.patch`. To use the same check from any Git project, run `agent-check --patch HEAD 'make test' > ../change.patch` after staging your edits.

Remove the work directory only after saving the work. Deleting it discards the task's commits, edits and untracked files.

## Parallel worktrees

Keep worktrees and package caches on the same filesystem so package managers can link files. Give each agent its own writable checkout. Leave Git's worker count unset unless you measure a benefit for your workload. In [756 verified checkouts](https://github.com/imraghavojha/owndesk/tree/efb49f2bb55ce65401e315f23ca45f15d58d45fe/checkout), automatic workers helped a single checkout and slowed four simultaneous checkouts on both four-CPU hosts.

If you know which directories a job needs, [a sparse worktree](https://github.com/imraghavojha/owndesk/blob/ae9c0f221ad45b609b9ee79eaa5258e8ec73bd1d/dependencies/scoped.md) can skip most files in a large repository. From a checkout, choose a new directory and replace `packages` and `scripts` with the paths you need.

```sh
git worktree add --no-checkout --detach ../job HEAD &&
  cd ../job &&
  git sparse-checkout set --cone --sparse-index -- packages scripts &&
  git read-tree -mu HEAD
```

This starts at the current commit. Local edits stay in the original checkout. Use `git grep -nF needle HEAD --` to search the whole commit. Add a missing directory with `git sparse-checkout add docs` or restore the full tree with `git sparse-checkout disable`. Start with a full checkout if the work needs most of the repository.

For repeated installs in mutually trusted pnpm 12 worktrees, try the [experimental global virtual store](https://pnpm.io/global-virtual-store) on a fresh checkout. This example assumes the packages are cached and the project can skip install scripts.

```sh
pnpm --config.virtual-store-type=global install --offline --frozen-lockfile --ignore-scripts
```

Run the project's normal checks. Dependencies are shared writable files, and some tools expect a local module layout. [T3 Code and Vue trials](https://github.com/imraghavojha/owndesk/tree/efb49f2bb55ce65401e315f23ca45f15d58d45fe/dependencies) used more disk on the first install and 85–87% less additional space on repeat installs. Concurrent Vue tests failed once with each store. Serial verification passed on another worker.

Group related reads in the regular shell. [Matched replays](https://github.com/imraghavojha/owndesk/tree/fb684319c13e589183dd2144c4ba000a21d1a950/shared) found most of the improvement came from fewer requests. [Four test suites](https://github.com/imraghavojha/owndesk/tree/34cda4bd5ffe72eee031b09c03691ab4c3f35e8b/checks) already ran concurrently through native Codex calls. Use `agent-check` when you want less output or a lower worker limit.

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

On a dedicated Ubuntu VM, enable lingering once for the account running the jobs. This starts its user manager at boot and keeps it running after logout. Skip this on accounts where services should end at logout.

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

Only status 0 confirms success. A running job returns 124 when the wait ends. A missing or failed job returns 1. Omit `--wait 60` to check immediately. The result includes the command's exit status. A terminated job may show `Result=success` and a signal number, so the helper also checks `ExecMainStatus`.

The logs command prints the last 4 KiB. Start prints the full log path. When finished, run `owndesk-job clean project-test` to remove the job and its log. Cleaning a running job stops it. To turn off lingering later, use `sudo loginctl disable-linger "$USER"`.

## Give each agent a Linux VM

Use this when a sandboxed client needs a project at a fixed path or its own OS. Projects live on a separate disk at `/work`. A new VM can start with the same Python virtualenv, compiled files and Git checkout. Its system disk, user home and SSH keys are fresh.

Use an x86-64 Linux host with KVM access, QEMU, `qemu-img`, `genisoimage`, OpenSSH and `mkfs.ext4`. On Ubuntu the packages include `qemu-system-x86 qemu-utils genisoimage openssh-client e2fsprogs`. Run the launcher as your normal user. Choose a verified, never-booted [Ubuntu Minimal](https://cloud-images.ubuntu.com/minimal/releases/) 24.04 or 26.04 amd64 qcow2 image or a [prepared base](#prepare-a-base-for-repeated-vm-launches). Keep it read-only at a fixed path. The guest needs access to Ubuntu mirrors.

From the OwnDesk checkout, create a new directory with a free loopback port and start the machine in the foreground.

```bash
ubuntu=/absolute/path/to/ubuntu-minimal.img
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

Inside the VM, set up a trusted project under `/work`. Keep credentials, personal configuration and login sessions out of that disk. Everything on it, including ignored files and Git remotes, will be visible to each worker.

```sh
cd /work
git clone https://github.com/pallets/flask.git
cd flask
python -m venv .venv
.venv/bin/pip install -e . pytest
```

Stop the seed VM cleanly after setup. With QEMU stopped, make the project disk read-only. From the OwnDesk checkout on the host, use a different directory and port for each worker.

```bash
chmod 400 ../seed/project.qcow2
tools/worker.sh "$ubuntu" ../fix 2223 ../seed/project.qcow2
tools/worker.sh "$ubuntu" ../review 2224 ../seed/project.qcow2
../fix/start
```

Run `../review/start` separately. Connect from each worker's directory as above. The project is still at `/work/flask`. Install and authenticate the client in each worker's home. Use the same Ubuntu release and system dependencies as the seed. New workers inherit only the project disk.

Restart the same worker with its `start` script to keep its edits. Each defaults to two virtual CPUs, 3 GiB RAM and two sparse 16 GiB disks. Set `CPUS` and `MEMORY` on `start` to change the first two. Keep the generated directories private. Never modify, move or delete either backing image while any worker depends on it. Keep the seed stopped.

## Prepare a base for repeated VM launches

On a Linux builder with QEMU and libguestfs, you can install the common packages once. Each new VM gets a private writable overlay and runs the normal cloud-init profile. This trades a larger base and a one-time build for smaller worker disks and a shorter first boot.

Start with a verified, **never booted** Ubuntu Minimal 24.04 or 26.04 amd64 qcow2 image. Set `ubuntu` to its absolute path. Check that `libguestfs-test-tool` works for the builder account and that the appliance can reach the Ubuntu mirrors. Run this in Bash from the OwnDesk checkout.

```bash
ubuntu=/path/to/ubuntu-minimal.img
work="$HOME/owndesk-images"
mkdir -m 700 "$work" &&
  tools/cloud-init.sh > "$work/owndesk.yaml" &&
  tools/cloud-init.sh --preinstall > "$work/preinstall.sh" &&
  cd "$work" &&
  qemu-img create -f qcow2 -F qcow2 -b "$ubuntu" stage.qcow2 &&
  virt-customize --format qcow2 -a stage.qcow2 --run preinstall.sh --truncate /etc/machine-id --no-logfile &&
  virt-sparsify --in-place --format qcow2 stage.qcow2 &&
  qemu-img convert -f qcow2 -O qcow2 -c -o compression_type=zstd stage.qcow2 base.qcow2 &&
  qemu-img compare -f qcow2 -F qcow2 stage.qcow2 base.qcow2 &&
  chmod 400 base.qcow2
```

After a successful build, keep `base.qcow2` read-only and discard the temporary stage. For each worker, choose a new disk name and create an overlay.

```sh
qemu-img create -f qcow2 -F qcow2 -b "$PWD/base.qcow2" worker-1.qcow2 15G
```

Boot the overlay with its own instance ID and SSH key. Supply `owndesk.yaml` as cloud-init user data. Keep the base in place while any worker depends on it. Each worker still needs mirror access. Build replacement bases from fresh Ubuntu images to pick up system updates.

## Build on the full T3 OS installer

For a dedicated PC, use the [T3 OS 0.0.8 release](https://github.com/pingdotgg/t3os/releases/tag/v0.0.8) with OwnDesk’s shell tools. From the OwnDesk checkout, choose a new directory outside the project.

```sh
tools/t3os.sh ~/t3os
```

This downloads the pinned release, verifies its SHA-256 and prepares a local installer tree. It adds the tools to `/usr/local/bin` in the image and appends the shell guide to the instructions that T3 OS gives Codex and Claude. The upstream installer handles storage, agents, development tools, networking and the T3 OS desktop. OwnDesk’s own desktop stays optional.

**Use a spare machine.** The script only prepares files. The T3 OS installer can erase a disk and grants the agent account passwordless sudo. Review [T3 OS security](https://github.com/pingdotgg/t3os/blob/v0.0.8/docs/security.md) and keep the built image private because it contains host keys.

Follow the [setup guide](https://github.com/pingdotgg/t3os/blob/v0.0.8/docs/setup-by-hand.md) in `~/t3os`. In step 1, install the prerequisites, skip the download and extraction, then run `cd ~/t3os` and check your SSH key. Set `T3OS_INSTALL_PING=0` in the build settings to turn off the upstream installation ping.

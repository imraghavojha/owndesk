# What changes on a fresh Ubuntu installation?

With [85badee](https://github.com/imraghavojha/owndesk/commit/85badeee2217563c265f386d2a576d679f7921d7), a user can install Openbox on a host without XFCE. This saved **30 packages and 37,368,832 bytes** in the package plan for the same Openbox desktop. Existing installations with both still select XFCE by default. No package is uninstalled.

We installed the lean set in an empty Ubuntu 26.04.1 amd64 KVM guest, without a desktop override. Install verification, two launch checks and nine local workflows passed. The second desktop used the manager. The workflows covered an idle desktop, a native save, a form, browser to editor, Unicode, recovery, storing and revisiting a page, and a Playwright download.

| Package plan | Packages installed or upgraded | Estimated change in package bytes |
|---|---:|---:|
| Openbox only | 259 | 1,586,709,504 |
| XFCE and Openbox | 289 | 1,624,078,336 |
| XFCE only | 286 | 1,622,553,600 |

## Sensitivity to the shared package set

The installed OwnDesk release used **41,619,604 bytes** and the T3 OS desktop component used **338,413 bytes**. We used the same apparent-byte method as the [hosted comparison](https://github.com/imraghavojha/owndesk/blob/85badeee2217563c265f386d2a576d679f7921d7/bench/cloud-paired/vm.sh). OwnDesk includes a Python environment, Playwright, Pillow and its native MCP front end. It misses the component-size target.

These totals add the component to each package estimate. The choice of common software changes the outcome.

| Fresh guest scenario | OwnDesk bytes | T3 OS 0.0.8 bytes |
|---|---:|---:|
| Common build tools, Chrome and editor, plus each desktop's dependencies | 1,628,329,108 | 1,748,582,893 |
| Also give both the same Noto and DejaVu fonts | 1,673,085,076 | 1,748,582,893 |
| Also give both FFmpeg and xterm | 1,850,656,916 | 1,828,961,773 |

With fonts, FFmpeg and xterm on both systems, OwnDesk costs about **20.7 MiB more**. The first row favors OwnDesk partly because T3 OS's desktop dependencies include additional fonts and multimedia libraries. These estimates describe packages added to a specific base. They exclude the base image, apt archives, downloaded build caches, optional sharing software, generated browser profiles, T3 Code itself and unrelated OS provisioning. They do not establish a whole-OS size advantage.

## Calculation

The base was the official `resolute-server-cloudimg-amd64.img` with SHA-256 `3deac6366b7ab3a2f0c60e96292362ec707ea245c8a5d3cbdff02f5afaa6f1c0`. Each scenario used the same initial dpkg status and Ubuntu indexes from December 29, 2026. Chrome Stable was 159.0.8154.112-1, Node was 22.22.1. A simulation against the saved base status after installation reproduced the original package plan and byte totals.

The [package inputs](inputs.sh) record the choices. Each set includes `common`. The box, combined and XFCE cases add `own` with Openbox, both managers or just the XFCE list. The T3 OS case adds [the upstream screen packages](https://github.com/pingdotgg/t3os/blob/d40d76f0d684dceb67251a382da00bfffab57d78/stick/root/usr/local/lib/t3os/packages.sh) and its system Pillow dependency. The fonts cases add `fonts-noto-core fonts-noto-mono fonts-dejavu-mono`. The common-box and common-t3 cases add the same fonts plus `ffmpeg xterm`.

For each set we ran `apt-get -s install --no-install-recommends` and checked for no removals. For each package scheduled for installation or upgrade, bytes are the candidate installed size minus the original installed size. For the Chrome deb we used its Installed-Size field in KiB. A 1 in [packages.csv](packages.csv) includes its row. This recalculates all eight plans.

```sh
python3 - <<'PY'
import csv
with open("packages.csv") as table:
    rows = list(csv.DictReader(table))
for key in list(rows[0])[2:]:
    sizes = [int(r["bytes"]) for r in rows if r[key] == "1"]
    print(key, len(sizes), sum(sizes))
PY
```

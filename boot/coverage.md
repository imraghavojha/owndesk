# How much space the tools use

[Run 52589189170](https://github.com/imraghavojha/owndesk/actions/runs/52589189170) started fresh 2-vCPU, 3 GiB guests on [Ubuntu Minimal](https://cloud-images.ubuntu.com/minimal/releases/). Both OwnDesk guests used the [three-tool profile](https://github.com/imraghavojha/owndesk/tree/0735d3a172f72aaf316d39c9f473f10f7613d4aa) generated from source. The hosted 26.04 job booted another clean overlay of the same image and installed all 31 packages in the [T3 OS base list](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/lib/t3os/packages.sh#L11-L14) with [firstboot's default recommendation policy](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/sbin/t3os-firstboot#L16-L17). All guests used the Ubuntu apt sources. GitHub's separate package source, user tools, browser, model clients and desktop are outside the comparison.

The [measurement script](tools.sh) recorded the root filesystem after syncing each install and before the Go and C builds. The values below use decimal GB. These are individual boots on [24.04](../52589189170/24.04/minimal/host.txt) and [26.04](../52589189170/26.04/minimal/host.txt). The later guest log records root usage again after the Go build. The JSON rows include the earlier values used here, the installed package sizes and every detected tool and Python module in the inventory.

| Cumulative installation | [24.04 GB](../52589189170/24.04/minimal/own-tools.jsonl) | Packages | [26.04 GB](../52589189170/26.04/minimal/own-tools.jsonl) | Packages |
| --- | ---: | ---: | ---: | ---: |
| OwnDesk | 1.318 | 404 | 1.505 | 406 |
| Add Python HTML and image support | 1.327 | 416 | 1.521 | 429 |
| Add developer CLI tools | 1.433 | 423 | 1.627 | 437 |
| Request the entire T3 OS base list | 2.355 | 626 | 2.611 | 647 |
| [Separate T3 OS base package guest](../52589189170/26.04/minimal/t3base-tools.jsonl) | — | — | 2.936 | 715 |

The OwnDesk installations used `--no-install-recommends` for all additions after first boot.

- The Python step installed `python3-bs4 python3-pil python3-requests`. Requests was already present. Checks cover parsing HTML, reading a pixel from a byte buffer and preparing an HTTP request locally.
- The CLI step requested `git-lfs gh fd-find file shellcheck procps iproute2`. Both images already had `ps` and `ss`. Checks cover a file search, a file type check, listing sockets and processes and running ShellCheck.
- The remaining packages came from the same base list used on the comparison guest. Both extended configurations checked pip, Git LFS, GitHub CLI, image tools, a short silent FFmpeg conversion, Go with network lookup off and the usual C and shell checks. See the logs for [24.04](../52589189170/24.04/minimal/own.txt), [26.04](../52589189170/26.04/minimal/own.txt) and the [26.04 comparison](../52589189170/26.04/minimal/t3base.txt).

At the final stage our 26.04 guest used **325 MB less disk (11.1%)** while retaining every detected command and Python module on the comparison guest. It also had ShellCheck, Beautiful Soup and the three OwnDesk tools. This is a comparison of package choices. Each OS can request packages without recommendations. Optional functionality in omitted packages can still matter. The 1.505 GB starting point has fewer tools, including no Go or FFmpeg. Neither base guest includes the Node, uv and additional user tools installed in [later T3 OS steps](https://github.com/pingdotgg/t3os/blob/v0.0.8/stick/root/usr/local/sbin/t3os-firstboot#L185-L192).

Run `coverage` in the [manual workflow](../.github/workflows/ci.yml) to repeat the inventory and checks.

## Moving common Python work into first boot

[Run 52594793259](https://github.com/imraghavojha/owndesk/actions/runs/52594793259) tested [a small change](compact.patch) to the three-tool profile. Install the requested packages without optional recommendations and include `file`, Beautiful Soup, Pillow and Requests from the Ubuntu archive. We used the same [checks](tools.sh) before adding any missing tools. A second stage added the developer CLI tools. A third requested all T3 OS base packages.

| Installation | [24.04 GB](../52594793259/24.04/minimal/own-tools.jsonl) | Packages | [26.04 GB](../52594793259/26.04/minimal/own-tools.jsonl) | Packages |
| --- | ---: | ---: | ---: | ---: |
| New first boot | 1.304 | 385 | 1.513 | 410 |
| Add developer CLI tools | 1.401 | 389 | 1.608 | 415 |
| Request all base packages | 2.341 | 602 | 2.592 | 625 |
| [Separate T3 OS base package guest](../52594793259/26.04/minimal/t3base-tools.jsonl) | — | — | 2.931 | 715 |

The 26.04 first boot cost about 8 MB more than the earlier guest. The 24.04 one used about 13 MB less. The final set on 26.04 included all commands and modules detected on the base comparison guest at 11.6% less disk usage. This still falls short of a 20% saving at comparable coverage. These results exclude user tools and the desktop. The package-layer release and the VM provisioned from a cloud image take different install paths. Compare [the exact guest inputs](../52594793259/26.04/minimal/host.txt) before interpreting the setup times.

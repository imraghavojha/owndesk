# Fresh Tk and Chrome input

The [immediate round](immediate.jsonl) starts input when Tk reports focus, when the web field fires its focus handler or when a button has had two animation frames. The [settled round](settled.jsonl) adds one second to both sides after the browser signal. It ran later on the same shared host. The [nine-attempt pilot](pilot.jsonl) was separate.

| Task | OwnDesk current | OwnDesk legacy | T3 OS | Pairs per OwnDesk path | Current time / T3 OS | Legacy time / T3 OS |
|---|---:|---:|---:|---:|---:|---:|
| Tk form | 9/9 | 9/9 | 9/9 | 9 | 0.861 | 1.168 |
| Chrome form | 9/9 | 9/9 | 1/9 | 1 | — | — |
| Twelve Chrome clicks | 9/9 | 9/9 | 1/9 | 1 | — | — |
| Chrome form after one second | 9/9 | 9/9 | 9/9 | 9 | 0.886 | 1.084 |
| Twelve Chrome clicks after one second | 9/9 | 9/9 | 9/9 | 9 | 0.872 | 0.864 |

Each time is the median of the nine matched successful time ratios. Timing starts before MCP launch and ends at the final application acknowledgment, including the requested pause. A valid PNG is required. Screenshot and stop are outside this time. Run `python3 report.py` to check the sequence, values, sizes and ratios. The raw data includes the screenshot lengths and dimensions. The images themselves were discarded.

OwnDesk's current path was faster in all nine settled form pairs and five of nine settled click pairs. Host load varied. Only one pair succeeded per path in each immediate Chrome task. Four T3 OS form attempts received a wrong first value, four timed out and eight click attempts timed out. The change in success rate with a pause is a reason to investigate focus and readiness. The experiments don't isolate the cause or measure model accuracy.

## Environment and protocol

One disposable Ubuntu 26.04.1 KVM guest on a shared XPS, two virtual CPUs, 2688 MiB of RAM, no swap, separate test accounts, Chrome Stable 159.0.8154.112, TigerVNC 1.15.0 and Openbox 3.6.1. Each trial used a fresh private desktop. The T3 OS base services stayed up throughout each round. We ran the trials serially in a repeating three-way rotation, starting with T3 OS, legacy and current. See the [original driver and fixtures](https://github.com/imraghavojha/owndesk/tree/922a1160c624963d84cd891356a711675ada4e17/bench/paired).

* OwnDesk used the [922a116 runtime](https://github.com/imraghavojha/owndesk/commit/922a1160c624963d84cd891356a711675ada4e17), staged in the guest with its identical locked dependencies, at 1280×800. Legacy invokes the Python server directly and uses `paste_text` and `pyautogui.press`. Current uses `bin/agent-desktop mcp`, `type_text` and `key`. Both use the same click code.
* [T3 OS 0.0.8](https://github.com/pingdotgg/t3os/tree/d40d76f0d684dceb67251a382da00bfffab57d78) ran at 1440×900. We omitted the tool call's thread metadata for this path so disconnect would release its space, as in the hosted fresh jobs. Its keyed sessions normally wait up to 30 minutes for reconnection.
* The driver ran in a user scope. Each round called `trial` for each app in order. Its arguments were the OwnDesk flag, task, batch number, stack label and delay in milliseconds. The order check in [report.py](report.py) gives the full schedule. Tk writes exact submitted fields to a file. The web server accepts submissions or twelve ordered trusted clicks on loopback.

# Private desktop

Use the `python` tool on the `pyautogui` server for this thread's screen.
In Claude Code, load the deferred tool once with ToolSearch `select:mcp__pyautogui__python` before the first GUI action. Keep clicks in Python even when discovery takes a moment.
Use a shared browser tab when the task specifically calls for one.
Thread identity selects the display, clipboard and persistent profiles. Let the service set DISPLAY.
Outside a thread, give shell commands a unique `AGENT_DESKTOP_ID`.

## Read and act

`log(launch("app", *args, wait=15))` returns the new window’s line, or the current windows and a timeout note. Use `wait=0` for commands without a window.
Read native controls with `log(ui())`. Pass a window ID to inspect another window.
Bring an open window forward with `subprocess.run(["wmctrl", "-ia", WINDOW_ID])`, then `log(windows())`.
For private web work use `page = browser()`. Prefer text, role and label locators. Read one region, such as a dialog, with `log(page.locator(...).aria_snapshot())`.
Check responsive layouts with `page.set_viewport_size(...)` and `page.evaluate(...)` to measure overflow.
Read visual states with `log(pyautogui.pixel(x, y))` or sample a saved `screenshot()`. For blinking lights, sample until both phases appear or a deadline expires.
Use `view()` only for layout or canvas work. For a small target, `display(screenshot().crop(box))` and add the crop origin back to click coordinates.
Use pyautogui for mouse and keyboard input and `paste_text(text)` for Unicode.
Batch known inputs while the target stays focused. End the batch when a dialog opens or another app takes over, and check the foreground before typing again.
In Galculator, use `pyautogui.write(digits, interval=0.15)` so repeated digits register.
In Calc, press Ctrl+Home before pasting a table that starts at A1. Confirm any Text Import dialog. Read the header and first data row with `log(ui(max_lines=250))` before saving.
On timeout, inspect the current state before repeating input. If the same step fails twice, confirm the window and switch between text reads and a screenshot. Check the file on disk or `page.url` before waiting again on a download or navigation.
Finish GUI actions inside the tool call. Apps started with launch may persist.
Code that runs past 100 seconds is stopped and its variables are reset. Split long waits across calls and start apps with launch.
Verify the result by reading it back: reopen or parse the saved file, or reload the page or setting.

## Evidence and takeover

Use shell lifecycle commands with the same thread ID.
Run `agent-desktop shot` for a PNG path and dimensions.
Capture a demo with `agent-desktop record start`, then `agent-desktop record stop`. Use the validated MP4 path it prints. Recording alone does not keep the desktop alive: keep working or stop within 30 minutes.
Stop recording before a login or private entry.
Run `agent-desktop handoff --wait --timeout 1800 "public reason"` in a streaming shell.
Send the URL and reason immediately. `--view-only` sets a viewer preference the human can turn off.
Closing the tab leaves the handoff pending until `agent-desktop release`. Wait for explicit release in the same turn.
Keep credentials in the human viewer and clipboard contents out of logs.
If the wait expires or the listener stops, have the operator resolve control with `agent-desktop release`.
After release check the fresh screen and foreground. Resume recording once sensitive content is off screen.
New desktops start with the sign-ins saved by `agent-desktop login`. A desktop that already has a Chrome profile keeps its own.
To save a sign-in for every later desktop, run `agent-desktop login URL` in a streaming shell and send its link.
When the human says they have signed in, run `AGENT_DESKTOP_ID=owndesk-login agent-desktop release` and wait for login to print `Saved.`

## Capacity and cleanup

A full pool frees an idle desktop whose agent has gone. If every desktop is in use, queue with `agent-desktop start --wait 900`.
Clean up only with `agent-desktop stop` for your thread. Never use pkill or killall.

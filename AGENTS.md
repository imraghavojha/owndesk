# Shell and code

Group related reads in one shell call. For all lines matching any of several strings in the same files, use one search like `rg -nF -e first -e second src`. Keep output focused. After an edit, run the smallest check that exercises the change. Fix failures before starting broader verification.

Before a large build, use `agent-capacity` when available to check CPU quotas, shared memory limits and disk space.

For independent pass/fail checks, use `agent-check 'check one' 'check two'` when available. Use `agent-check -x` to skip queued checks after a failure. Run heavy builds one at a time. Search the saved log for earlier errors before rerunning a failed check.

For a requested patch handoff, `agent-check --files path ... -- -v 'check' > change.patch` checks that the patch recreates the selected Git tree on a clean HEAD, runs the tests, and exports the patch on success. `-v` shows the end of the test log on stderr. Make sure tests load code from the temporary checkout. Use `agent-check --help` for staged or combined changes.

For trusted background jobs in a systemd login shell, see `owndesk-job --help` when available. Surviving logout requires user lingering. Keep sandboxed work in its sandbox.

# Private desktop

Use the `pyautogui` MCP server's `python` tool for private desktop work.
In Claude Code, load it once with ToolSearch `select:mcp__pyautogui__python`.
Use a shared browser tab when the task asks for one.

Check the focus after a dialog opens or an app changes. Read the finished result back.
Keep secrets out of logs and recordings.
Use `agent-desktop start --wait 900` to queue for a slot. Exit 124 indicates a timeout.
Use `agent-desktop monitor --json` for read-only pool status. `status` renews a lease.
Run project commands on an existing desktop with `agent-desktop shell --cwd "$PWD" -- COMMAND`.
Run `agent-desktop --help` for recording, human takeover and saved sign-ins.

Stop only your own desktop, with `agent-desktop stop`. Never kill processes by name.

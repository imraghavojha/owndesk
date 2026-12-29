# Shell and code

Keep source work and data analysis headless. Use `agent-check -j 2 'check one' 'check two'` for independent exit-code checks when available. Run a command directly to see its full output.

If the `work` MCP server is connected, use `shell` for short commands and `python` for repeated analysis. Each shell is fresh. Python keeps variables between calls. Use the terminal for interactive commands or jobs over 60 seconds.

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

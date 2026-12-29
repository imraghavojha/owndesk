# Shell and code

Group related reads and searches in one shell call. Keep output focused. When practical, run the relevant check immediately after editing.

Before a large build, use `agent-capacity` when available to check CPU quotas, shared memory limits and disk space.

For independent pass/fail checks, use `agent-check 'check one' 'check two'` when available. Run heavy builds one at a time. Use the shell directly for full logs or interactive commands.

# Private desktop

Use the `pyautogui` MCP server's `python` tool for private desktop work.
In Claude Code, load it once with ToolSearch `select:mcp__pyautogui__python`.
Use a shared browser tab when the task asks for one.

Check the focus after a dialog opens or an app changes. Read the finished result back.
Keep secrets out of logs and recordings.
Run `agent-desktop --help` for recording, human takeover and saved sign-ins.

Stop only your own desktop, with `agent-desktop stop`. Never kill processes by name.

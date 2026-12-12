"""Use the existing Python registration and exec the experiment's single native front."""
from hashlib import sha256
import math
import os
from pathlib import Path
import sys

thread_id = os.environ.get("T3CODE_THREAD_ID")


def call_seconds():
    try:
        seconds = float(os.environ.get("OWNDESK_CALL_SECONDS", 100))
    except ValueError:
        return 100.0
    return seconds if math.isfinite(seconds) and seconds > 0 else 100.0


def state_dir(create=True):
    if not thread_id or not thread_id.strip() or any(
        ord(char) < 32 or ord(char) == 127 or char == "$" for char in thread_id
    ) or thread_id == "%T3CODE_THREAD_ID%":
        raise RuntimeError("A resolved T3CODE_THREAD_ID is required.")
    if os.environ.get("AGENT_DESKTOP_ID", thread_id) != thread_id:
        raise RuntimeError("AGENT_DESKTOP_ID does not match T3CODE_THREAD_ID.")
    token = sha256(os.fsencode(thread_id)).hexdigest()[:12]
    state = Path.home() / ".local/state/agent-desktop" / token
    if create:
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
    return state


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    try:
        state = state_dir(create=False)
        error = ""
    except RuntimeError as invalid:
        state, error = "", str(invalid)
    binary = root / "owndesk-mcp"
    os.execv(binary, [binary, sys.executable, state, str(call_seconds()), error])

"""Validate the registered thread and replace this process with the stdio supervisor."""
from hashlib import sha256
import math
import os
import sys


def call_seconds(env):
    try:
        seconds = float(env.get("OWNDESK_CALL_SECONDS", 100))
    except ValueError:
        return 100.0
    return seconds if math.isfinite(seconds) and seconds > 0 else 100.0


def state_dir(env):
    thread_id = env.get("T3CODE_THREAD_ID")
    if not thread_id or not thread_id.strip() or any(
        ord(char) < 32 or ord(char) == 127 or char == "$" for char in thread_id
    ) or thread_id == "%T3CODE_THREAD_ID%":
        raise RuntimeError("A resolved T3CODE_THREAD_ID is required.")
    if env.get("AGENT_DESKTOP_ID", thread_id) != thread_id:
        raise RuntimeError("AGENT_DESKTOP_ID does not match T3CODE_THREAD_ID.")
    token = sha256(os.fsencode(thread_id)).hexdigest()[:12]
    home = os.path.expanduser("~")
    if home == "~":
        raise RuntimeError("Cannot locate the desktop state directory.")
    return os.path.join(home, ".local/state/agent-desktop", token)


def pin_release(root):
    # A connected client can be idle before its first tool call, with neither
    # a desktop unit nor a state directory. Hold the release through exec.
    import fcntl

    directory = os.path.dirname(root)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        if not os.path.samestat(os.fstat(fd), os.stat(directory)):
            sys.exit("Release changed. Reconnect through current.")
    except OSError:
        sys.exit("Release is being retired. Reconnect through current.")
    os.set_inheritable(fd, True)


def serve(env, python=sys.executable):
    root = os.path.dirname(os.path.realpath(__file__))
    if os.path.isfile(os.path.join(root, "..", ".complete")):
        pin_release(root)
        python = os.path.join(root, ".venv/bin/python")
    try:
        state = state_dir(env)
        error = ""
    except RuntimeError as invalid:
        state, error = "", str(invalid)
    binary = os.path.join(root, "owndesk-mcp")
    os.execve(binary, [binary, python, state, str(call_seconds(env)), error], env)


if __name__ == "__main__":
    serve(os.environ)

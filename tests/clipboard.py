"""Check restored rich and large clipboard targets and the lifetime of the owner on Xvfb."""
import marshal
from pathlib import Path
import select
import subprocess
import sys
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location

CLIP = ["xclip", "-selection", "clipboard"]
HELPER = Path(__file__).resolve().parents[1] / "lib/text.py"


def delayed_owner():
    spec = spec_from_file_location("clipboard_helper", HELPER)
    helper = module_from_spec(spec)
    spec.loader.exec_module(helper)
    with ExitStack() as stack:
        original = hold(stack, [("UTF8_STRING", "UTF8_STRING", 8, b"original")])
        previous = helper.clipboard_owner()
        # Emulate a long scheduling delay before a real xclip takes ownership.
        temporary = stack.enter_context(subprocess.Popen(
            [sys.executable, "-c", "import os,time,sys; time.sleep(1.5); os.execvp(sys.argv[1],sys.argv[1:])",
             *CLIP, "-in", "-verbose"], stdin=subprocess.PIPE, stderr=subprocess.PIPE))
        stack.callback(temporary.kill)
        with temporary.stdin:
            temporary.stdin.write(b"delayed")
        try:
            helper.wait_for_owner(temporary, previous, timeout=.05)
        except RuntimeError as error:
            assert "No keys sent" in str(error)
        else:
            raise AssertionError("accepted the previous clipboard owner")
        helper.wait_for_owner(temporary, previous)
        assert original.wait(timeout=3) == 0
        assert subprocess.check_output(CLIP + ["-o"], timeout=3) == b"delayed"
    print("PASS slow xclip startup and bounded ownership timeout")


def hold(stack, entries):
    owner = stack.enter_context(subprocess.Popen(
        ["/usr/bin/python3", "-B", HELPER, "_hold"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL))
    stack.callback(owner.kill)
    with owner.stdin:
        marshal.dump(entries, owner.stdin)
    assert select.select([owner.stdout], [], [], 5)[0], "clipboard startup exceeded five seconds"
    assert owner.stdout.readline() == b"ready\n", "clipboard owner exited before readiness"
    return owner


def check(entries):
    names = set(subprocess.check_output(CLIP + ["-o", "-target", "TARGETS"], timeout=3).decode().split())
    for name, _, _, data in entries:
        assert name in names
        assert subprocess.check_output(CLIP + ["-o", "-target", name], timeout=5) == data


def test():
    with ExitStack() as stack:
        text = [("UTF8_STRING", "UTF8_STRING", 8, "résumé 東京 · 👓".encode())]
        rich = [*text, ("text/html", "text/html", 8, b"<i>two</i>"),
                ("application/x-owndesk", "application/x-owndesk", 8, bytes(range(256))*5000)]
        previous = hold(stack, rich)
        check(rich)
        current = hold(stack, text)
        assert previous.wait(timeout=3) == 0
        check(text)
        assert current.poll() is None
        print("PASS clipboard owner preserves text, HTML and large binary targets until replacement")


if __name__ == "__main__":
    test()
    delayed_owner()

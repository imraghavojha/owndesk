"""Check restored rich and large clipboard targets and the lifetime of the owner on Xvfb."""
import marshal
from pathlib import Path
import select
import subprocess
import sys
from contextlib import ExitStack

CLIP = ["xclip", "-selection", "clipboard"]
HELPER = Path(__file__).resolve().parents[1] / "lib/text.py"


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

"""Emit only fixed test labels and source locations. Never print lab stdout, URLs or journals."""
from pathlib import Path
import re
import subprocess
import sys

passed = skipped = 0
with subprocess.Popen(sys.argv[1:], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                      text=True, errors="replace") as child:
    for line in child.stdout:
        if re.fullmatch(r"(?:SAFE|PASS) [a-z0-9._-]+(?: [a-z_]+=[0-9.]+)+\n", line):
            print(line.strip(), flush=True)
        if line.startswith("PASS "):
            passed += 1
            print(f"Installed check {passed} completed", flush=True)
        elif line.startswith("SKIP"):
            skipped += 1
        elif match := re.search(r'File "([^"]+\.py)", line (\d+), in (\w+)', line):
            name = Path(match[1]).name
            if re.fullmatch(r"[a-zA-Z0-9_-]+\.py", name):
                print(f"  {name}:{match[2]} {match[3]}", flush=True)
        elif match := re.match(r"[ |+]*([a-zA-Z]+(?:Error|Exception|Expired)):", line):
            print(match[1], flush=True)
if child.returncode or skipped or not passed:
    sys.exit(f"Installed suite failed (exit {child.returncode}, completed {passed}, skipped {skipped})")
print(f"PASS installed suite, {passed} checks, no skips")

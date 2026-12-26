"""Block on disposable VM. Balance position by permuting all orders within a block."""
import itertools
import json
from pathlib import Path
import random
import sys

PLAN = json.loads(Path(__file__).with_name("plan.json").read_text())


def order(seed, plan=PLAN):
    arms = ("own", "rc3") if plan["suite"] in ("diagnostic", "forensics") else ("own", "t3")
    if plan.get("candidate"):
        arms += ("box" if plan.get("openbox") else "opt",)
    if plan.get("paired_only"):
        arms = ("t3", "box")
    perms = list(itertools.permutations(arms))
    block, slot = divmod(plan["seeds"].index(seed), len(perms))
    random.Random(plan["seeds"][0] + block).shuffle(perms)
    return perms[slot]


if __name__ == "__main__":
    print(*order(int(sys.argv[1])))


def cells(seed, tasks):
    result = [(task, n) for task in tasks for n in (1, 2, 4)]
    random.Random(f"schedule:{seed}").shuffle(result)
    return result

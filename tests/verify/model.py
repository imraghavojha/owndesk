"""Deterministic pool model with replayable transition checks. No X server or clock required."""
import argparse
from collections import Counter
from dataclasses import dataclass
import random
import sys

from runtime import token

THREADS = ("amber", "blue", "coral")
TOKENS = tuple(map(token, THREADS))
# Real policy thresholds in seconds, explicit polls for queued requests.
ACTIONS = "start attach detach begin finish timeout take disconnect release stop stale reap wait poll".split()


@dataclass
class Desktop:
    lease: int
    generation: int
    busy: bool = False
    human: bool = False
    listener: bool = False


class Pool:
    def __init__(self):
        self.now = 1_000_000
        self.live = {}
        self.clients = set()
        self.queue = {}
        self.generation = 0

    def step(self, event):
        if event.startswith("+"):
            self.now += int(event)
            return "clock"
        i, action = int(event[0]), event[1:]
        d = self.live.get(i)
        if action == "detach":
            self.clients.discard(i)
            return "detached"
        if action == "attach":
            self.clients.add(i)
            return "attached"
        if action == "poll":
            if i not in self.queue:
                return "noop"
            if self.now >= self.queue[i]:
                del self.queue[i]
                return "expired"
        if action in ("start", "wait", "poll"):
            if action == "wait":
                self.queue.setdefault(i, self.now + 120)
            if d is None:
                if len(self.live) == 2:
                    idle = [(v.lease, TOKENS[j], j) for j, v in self.live.items()
                            if not v.busy and not v.human and j not in self.clients and self.now - v.lease >= 60]
                    if not idle:
                        return "full" if action == "start" else "queued"
                    del self.live[min(idle)[2]]
                self.generation += 1
                self.live[i] = Desktop(self.now, self.generation)
                outcome = "new"
            else:
                d.lease = self.now
                outcome = "reuse"
            self.queue.pop(i, None)
            return outcome
        if d is None:
            return "noop"
        if action == "reap":
            if not (d.busy or d.human) and self.now - d.lease >= 1800:
                del self.live[i]
                return "cleaned"
            return "retained"
        if action == "stale":
            return "rejected"
        if action == "begin" and not d.busy:
            d.lease = self.now
            if d.human:
                return "blocked"
            d.busy = True
            return "running"
        if d.busy:
            if action in ("finish", "timeout"):
                d.busy = False
                if action == "finish":
                    d.lease = self.now
                return action
            return "noop"
        if action == "take":
            d.human = d.listener = True
            d.lease = self.now
            return "taken"
        if d.human:
            if action == "disconnect":
                d.listener = False
                return "lost-viewer"
            if action == "release":
                d.human = d.listener = False
                d.lease = self.now
                return "released"
        if action == "stop":
            del self.live[i]
            return "stopped"
        return "noop"


def check(events, counts, driver=None):
    world = Pool()
    generations = {}
    for event in events:
        target = None if event.startswith("+") else int(event[0])
        deadline = world.queue.get(target)
        was = world.live.get(target)
        disconnected = was and was.human and not was.listener
        old = {i: (d.generation, d.lease, d.busy, d.human) for i, d in world.live.items()}
        outcome = world.step(event)
        counts[outcome] += 1
        if outcome == "new":
            fresh = world.live[target]
            if target in generations:
                assert fresh.generation > generations[target], "restarted the previous generation"
                assert not (fresh.human or fresh.busy or fresh.listener), "inherited old control"
                counts["restarted"] += 1
            generations[target] = fresh.generation
        if outcome == "taken" and disconnected:
            assert world.live[target].listener, "reattachment did not restore the listener"
            counts["reattached"] += 1
        if event.endswith("poll") and deadline is not None:
            if world.now >= deadline:
                assert outcome == "expired" and target not in world.queue, "expired caller was admitted"
            elif outcome in ("new", "reuse"):
                assert target not in world.queue, "duplicate queue admission"
                counts["admitted"] += 1
            else:
                assert outcome == "queued" and world.queue[target] == deadline, "lost wait deadline"
        assert len(world.live) <= 2, "over capacity"
        assert all(not (d.human and d.busy) and (d.human or not d.listener)
                   for d in world.live.values()), "simultaneous control"
        for i, (generation, lease, running, human) in old.items():
            if i not in world.live:
                if event == f"{i}stop":
                    continue
                assert not human and not running, "active eviction"
                if event == f"{i}reap":
                    assert world.now - lease >= 1800, "early reap"
                else:
                    assert i not in world.clients and world.now - lease >= 60 and outcome == "new", "bad eviction"
                    counts["evicted"] += 1
            else:
                d = world.live[i]
                assert d.generation == generation, "reused wrong generation"
                if human and event != f"{i}release":
                    assert d.human, "unreleased takeover"
                if event == f"{i}stale":
                    assert d.lease == lease and outcome == "rejected", "stale work accepted"
        if driver:
            driver.step(event, outcome, world)


def generate(seed):
    rng = random.Random(seed)
    events = []
    for _ in range(40):
        if rng.randrange(6) == 0:
            events.append("+" + str(rng.choice((1, 59, 60, 120, 1799, 1800))))
        else:
            events.append(str(rng.randrange(3)) + rng.choice(ACTIONS + ["start", "wait", "begin", "take"]))
    return events


def shrink(events, fails):
    """Delete chunks, then individual steps while preserving the same failure."""
    size = len(events) // 2 or 1
    while size:
        i = 0
        while i < len(events):
            candidate = events[:i] + events[i + size:]
            if fails(candidate):
                events = candidate
            else:
                i += 1
        size //= 2
    return events


def run(events, counts, cli, fault=None):
    if cli:
        from fixture import fixture
        with fixture(fault) as driver:
            check(events, counts, driver)
    else:
        check(events, counts)


def failure(events, cli, fault=None):
    try:
        run(events, Counter(), cli, fault)
    except AssertionError as exc:
        return str(exc)
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--events", help="comma-separated minimized replay")
    p.add_argument("--cli", action="store_true", help="also compare the real allocator against a fake manager")
    p.add_argument("--mutations", action="store_true")
    p.add_argument("--fault", help="replay a named fault in a temporary copy (expects a failure)")
    args = p.parse_args()
    if not 1 <= args.count <= 1_000_000 or not __debug__:
        p.error("positive bounded sequence count and assertions required")
    if args.fault:
        from fixture import MUTANTS
        if args.fault not in MUTANTS:
            p.error("unknown mutation")
        args.cli = True
        if not args.events:
            args.events = MUTANTS[args.fault][3].replace(" ", ",")
    counts = Counter()
    for seed in range(args.seed, args.seed + args.count):
        events = args.events.split(",") if args.events else generate(seed)
        try:
            run(events, counts, args.cli, args.fault)
        except AssertionError as exc:
            minimal = shrink(events, lambda e: failure(e, args.cli, args.fault) == str(exc))
            print(f"FAIL seed={seed} {exc}\npython3 tests/verify/model.py "
                  f"{'--cli ' if args.cli else ''}{'--fault ' + args.fault + ' ' if args.fault else ''}--events {','.join(minimal)}", file=sys.stderr)
            raise
    if args.fault:
        p.error("planted fault survived this replay")
    if not args.events and (args.count >= 100_000 or (args.cli and args.seed == 0 and args.count >= 200)):
        for outcome in ("evicted", "rejected", "blocked", "queued", "expired", "cleaned", "timeout", "released",
                        "admitted", "restarted", "reattached"):
            assert counts[outcome] > 0, outcome
    print(f"PASS {'CLI differential' if args.cli else 'simulation'} sequences={args.count} "
          f"first_seed={args.seed} {dict(sorted(counts.items()))}", flush=True)
    if args.mutations:
        from fixture import MUTANTS
        for name, (_, _, _, steps) in MUTANTS.items():
            events = steps.split()
            assert failure(events, True) is None, f"unmodified control failed: {name}"
            reason = failure(events, True, name)
            assert reason, f"survived: {name}"
            assert reason.startswith("mismatch"), reason
            minimal = shrink(events, lambda e: failure(e, True, name) == reason)
            assert failure(minimal, True, name) == reason
            print(f"REJECTED {name} {','.join(minimal)} ({reason})", flush=True)


if __name__ == "__main__":
    main()

"""Synthetic counters only. Disappearing and reused TIDs must never subtract another thread's work."""
from meter import Snapshot, TICKS, interval

a = Snapshot(host={"some_us": 5})
b = Snapshot(host={"some_us": 6})
worker = (2, 10, 2, 10, "worker")
a.tasks[worker] = 1_000_000_000, 37
b.tasks[worker] = 1_000_000_500, 40
a.waited[(2, 10, "worker")] = 5
b.waited[(2, 10, "worker")] = 7
a.tasks[(3, 10, 4, 20, "chrome")] = 1_000_000_001, 500
b.tasks[(3, 10, 4, 60, "chrome")] = 1_500_000, 1
diff = interval(a, b, .08, 8)
assert diff["direct_cpu_s"] == 2/TICKS + .0000005
assert diff["app_cpu_s"] == .0015 and diff["cpu_s"] == .08
assert diff["schedules"] == {"worker": 3, "chrome": 1}
assert diff["exited_threads"] == 1 and diff["host_change"] == {"some_us": 1}
print("PASS synthetic scheduling and CPU counter deltas")

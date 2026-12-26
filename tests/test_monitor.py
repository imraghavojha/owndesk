import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from host import Result
import monitor

SECRET = "do-not-print-this"
TOKEN = "abc012345678"


class Monitor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runtime = Path(tmp.name)
        folder = self.runtime / f"agent-desktop-{TOKEN}"
        folder.mkdir(mode=0o700)
        self.lease = folder / "lease"
        self.lease.touch()
        os.utime(self.lease, (1, 1))
        (folder / "apps.log").write_text(SECRET)
        (folder / "display").write_text(SECRET)
        self.waiter = self.runtime / "agent-desktop-wait.test"
        ticks = Path("/proc/self/stat").read_text().rsplit(") ", 1)[1].split()[19]
        self.waiter.write_text(f"{os.getpid()} {ticks}\n")
        os.utime(self.waiter, (2, 2))

    def local(self):
        def manager(*args, **kwargs):
            if args[0] == "list-jobs":
                return Result(0, f"10 agent-desktop@{TOKEN}.service start running\n"
                              "11 agent-desktop@222222222222.service start waiting")
            self.assertEqual(args[0], "show")
            return Result(0, f"""Id=agent-desktop@{TOKEN}.service
ActiveState=active
MemoryCurrent=2097152
TasksCurrent=27
Description={SECRET}

Id=agent-desktop@333333333333.service
ActiveState=deactivating

Id=agent-desktop@000000000000.service
ActiveState=failed
Result={SECRET}

Id=agent-desktops.slice
MemoryCurrent=8388608
MemoryMax=1073741824""")

        def journal(cmd, **kwargs):
            self.assertEqual(cmd[0], "journalctl")
            self.assertNotIn("MESSAGE", " ".join(cmd))
            self.assertIn("UNIT_RESULT=oom-kill", cmd)
            stamp = str(int(time.time() * 1e6))
            events = [
                {"USER_UNIT": f"agent-desktop@{TOKEN}.service", "UNIT_RESULT": "timeout"},
                {"_SYSTEMD_USER_UNIT": "agent-desktop-reaper.service", "SERVICE_RESULT": "oom-kill"},
                {"USER_UNIT": "other.service", "JOB_RESULT": "failed"},
                {"USER_UNIT": ["other.service"], "UNIT_RESULT": "timeout"},
                {"USER_UNIT": "agent-desktop-reaper.service", "UNIT_RESULT": SECRET},
            ]
            return Result(0, "\n".join(json.dumps(dict(event, MESSAGE=SECRET, __REALTIME_TIMESTAMP=stamp))
                                      for event in events), SECRET)

        with patch.object(monitor, "ctl", side_effect=manager), patch.object(monitor, "run", side_effect=journal):
            return monitor.snapshot(self.runtime)

    def test_queue_failure_and_lease(self):
        before = self.lease.stat()
        snapshot = self.local()
        self.assertTrue(monitor.validate(snapshot))
        for private in (TOKEN, SECRET, str(self.runtime)):
            self.assertNotIn(private, json.dumps(snapshot) + monitor.render(snapshot))
        self.assertEqual(snapshot["queue"]["occupied"], 3)
        self.assertEqual(snapshot["queue"]["starting"], 1)
        self.assertEqual(snapshot["queue"]["stopping"], 1)
        self.assertEqual(snapshot["queue"]["waiting"], 1)
        self.assertEqual(snapshot["resources"]["pool_memory_mib"], 8)
        self.assertEqual(snapshot["failed_units"], 1)
        self.assertEqual([f["result"] for f in snapshot["recent_failures"]], ["oom-kill", "timeout"])
        active, = (d for d in snapshot["desktops"] if d["state"] == "active")
        self.assertEqual(active["memory_mib"], 2)
        self.assertFalse(active["ready"])
        self.assertGreater(active["lease_age_s"], 123)
        self.assertEqual(before.st_mtime_ns, self.lease.stat().st_mtime_ns)
        self.assertEqual(before.st_ctime_ns, self.lease.stat().st_ctime_ns)

    def test_ignore_pid_reuse_and_dead_or_linked_waiters(self):
        for content in (f"{os.getpid()} 1\n", "invalid", "99999999 1", "1 2 3"):
            self.waiter.write_text(content)
            self.assertEqual(monitor.waiting(self.runtime, 99999), (0, None))
        self.waiter.unlink()
        self.waiter.symlink_to(self.lease)
        self.assertEqual(monitor.waiting(self.runtime, 99999), (0, None))
        self.waiter.unlink()
        os.mkfifo(self.waiter)
        self.assertEqual(monitor.waiting(self.runtime, 99999), (0, None))

    def test_ssh_fixed_command_and_untrusted_output(self):
        snapshot = self.local()
        with patch.object(monitor, "ssh", return_value=Result(0, json.dumps(snapshot), SECRET)) as remote:
            self.assertEqual(monitor.remote("args"), snapshot)
            remote.assert_called_once_with("args", 'exec "$HOME/.local/lib/owndesk/current/bin/agent-desktop" monitor --json')
        for bad in (SECRET + json.dumps(snapshot), "null", "[]",
                    json.dumps(dict(snapshot, extra=SECRET)),
                    json.dumps(dict(snapshot, resources=dict(snapshot["resources"], cpu_count=SECRET))),
                    json.dumps(dict(snapshot, recent_failures=[{"result": SECRET, "age_s": 10}])),
                    json.dumps(dict(snapshot, desktops=[dict(row, state=SECRET) for row in snapshot["desktops"]]))):
            with patch.object(monitor, "ssh", return_value=Result(0, bad)):
                data = monitor.remote(None)
                self.assertFalse(data["ok"])
                self.assertNotIn(SECRET, json.dumps(data) + monitor.render(data))
        with patch.object(monitor, "ssh", return_value=Result(255, SECRET, "Permission denied " + SECRET)):
            self.assertEqual(monitor.remote(None), monitor.error("auth"))

    def test_manager_failure_is_not_an_empty_pool(self):
        with patch.object(monitor, "ctl", return_value=Result(1, SECRET, SECRET)):
            self.assertEqual(monitor.snapshot(self.runtime), monitor.error("manager"))


if __name__ == "__main__":
    unittest.main()

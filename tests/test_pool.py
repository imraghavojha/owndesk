"""The manager must observe the same slot rules as the standalone CLI."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import pool


TOKEN = "012345abcdef"
NAME = f"agent-desktop@{TOKEN}.service"


def unit(state, job=0, name=NAME, kind=""):
    return (name, "", "loaded", state, "", "", "", job, kind, "")


class Pool(unittest.TestCase):
    def test_pending_and_live_count_once(self):
        queued = "000000000001"
        others = [unit("inactive", 2, f"agent-desktop@{queued}.service", "start"),
                  unit("inactive", 3, "agent-desktop@000000000002.service", "stop"),
                  unit("active", name="other.service")]
        for state in pool.LIVE:
            self.assertEqual(pool.occupancy([unit(state, 1, kind="start"), *others]), [queued, TOKEN])
        self.assertEqual(pool.occupancy([unit("failed"), unit("inactive")]), [])

    def test_queries_never_cache_transitions(self):
        manager = Mock()
        manager.ListUnitsByPatterns.side_effect = [
            [unit("active")], [unit("active", 123)], [unit("activating")],
            [unit("deactivating")], [unit("active", name="wrong")], []]
        self.assertEqual(pool.read_units(manager, "state", TOKEN), "ActiveState=active\nJob=")
        for _ in range(4):
            self.assertIsNone(pool.read_units(manager, "state", TOKEN))
        self.assertEqual(pool.read_units(manager, "state", TOKEN), "ActiveState=inactive\nJob=")

    def test_guard_rechecks_jobs_and_takeover(self):
        manager = Mock()
        viewer = NAME.replace("@", "-handoff@")
        for rows, expected in [
                ([unit("active")], "active"),
                ([unit("active"), unit("inactive", name=viewer)], "active"),
                ([unit("active"), unit("active", name=viewer)], None),
                ([unit("active"), unit("inactive", 9, viewer)], None),
                ([unit("active", 8)], None), ([], None)]:
            manager.ListUnitsByPatterns.return_value = rows
            self.assertEqual(pool.read_units(manager, "guard", TOKEN), expected)

    def test_reject_unrelated_process_before_migration(self):
        import os
        with patch.object(Path, "samefile", return_value=False), self.assertRaisesRegex(ValueError, "Unexpected helper"):
            pool.attach(os.getpid(), TOKEN)

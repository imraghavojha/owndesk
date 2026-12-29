"""Shortcuts must fail back to the CLI whenever ownership is uncertain."""
from contextlib import ExitStack
import fcntl
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp"))
import worker


class StartupTests(unittest.TestCase):
    def test_environment_framing(self):
        data = b"HOME=/x=\xff\x00OTHER=with\nnewline\x00"
        stream = BytesIO(len(data).to_bytes(8, "big") + data + b'{"code":"pass"}\n')
        self.assertEqual(worker.read_environment(stream), {b"HOME": b"/x=\xff", b"OTHER": b"with\nnewline"})
        self.assertEqual(stream.read(), b'{"code":"pass"}\n')
        for frame in (b"", b"\x00"*7, (100).to_bytes(8, "big") + data):
            with self.assertRaises(EOFError):
                worker.read_environment(BytesIO(frame))
        with self.assertRaises(ValueError):
            worker.read_environment(BytesIO(b"\xff" * 8))

    def test_first_shortcut_after_launch(self):
        with patch.object(worker, "first_launch_input", True), patch.object(worker, "desktop_x11") as display, \
                patch.object(worker.time, "sleep") as sleep, patch.object(worker, "send_keys") as send, \
                patch.object(worker, "fast_session", True):
            focus = display.return_value.get_input_focus
            focus.return_value.focus.id = 41
            focus.return_value.focus.query_tree.return_value.parent.id = 13
            active = patch.object(worker, "desktop_clients", side_effect=[(None, None, i) for i in (12, 13, 13, 13)])
            active.start()
            self.addCleanup(active.stop)
            with self.assertRaisesRegex(RuntimeError, "Focus changed"):
                worker.key("ctrl", "end")
            send.assert_not_called()
            worker.key("ctrl", "end")
            worker.key("ctrl", "s")
            self.assertEqual(send.call_count, 2)
            self.assertEqual(sleep.call_count, 2)
            worker.first_launch_input = True
            worker.type_text("hello")
            worker.key("ctrl", "s")
            self.assertEqual(sleep.call_count, 2)

    def test_unknown_modifier_never_types_the_remaining_key(self):
        gui = Mock()
        gui.isValidKey.side_effect = {"ctrl", "s"}.__contains__
        with patch.dict(worker.namespace, pyautogui=gui), patch.object(worker, "fast_session", False):
            with self.assertRaisesRegex(ValueError, "cmd"):
                worker.key("cmd", "s")
            gui.hotkey.assert_not_called()
            worker.key("Control", "s")
            gui.hotkey.assert_called_once_with("ctrl", "s")

    def test_crlf_types_one_return_and_preserves_blank_lines(self):
        with patch.object(worker, "send_keys") as send:
            worker.type_text("a\r\nb\n\nc\r")
        send.assert_called_once_with([("a",), ("enter",), ("b",), ("enter",), ("enter",), ("c",), ("enter",)])

    def test_unrelated_input_target(self):
        client = Mock()
        root = client.screen.return_value.root
        focus = client.get_input_focus.return_value
        focus.focus.id = 35
        focus.focus.query_tree.return_value.parent = root
        self.assertFalse(worker.focus_belongs_to(client, 11))
        self.assertTrue(worker.focus_belongs_to(client, 35))
        focus.focus = 0
        self.assertFalse(worker.focus_belongs_to(client, 35))

    def test_browser_text_never_sent_after_focus_change(self):
        with patch.object(worker, "first_launch_input", "browser"), patch.object(worker, "desktop_x11"), \
                patch.object(worker, "desktop_clients", side_effect=[(None, None, 4), (None, None, 5)]), \
                patch.object(worker, "send_keys") as send, self.assertRaisesRegex(RuntimeError, "Focus changed"):
            worker.type_text("example")
        send.assert_not_called()

    def test_repeated_keys_in_editors_and_calculators(self):
        with patch.object(worker, "fast_session", True), patch.object(worker, "desktop_x11") as display, \
                patch.object(worker, "desktop_clients", return_value=(None, None, 42)), \
                patch.object(worker.time, "sleep") as sleep, patch.dict(worker.button_times, clear=True):
            window = display.return_value.create_resource_object.return_value
            for name in ("mousepad", "org.xfce.mousepad"):
                window.get_wm_class.return_value = (name, name.title())
                writer = Mock()
                worker.steady_typing(writer)("coffee")
                self.assertEqual([c.args[0] for c in writer.typewrite.call_args_list], [(c,) for c in "coffee"])
                self.assertEqual([c.args for c in sleep.call_args_list], [(.005,), (.005,)])
                sleep.reset_mock()
            window.get_wm_class.return_value = ("galculator", "Galculator")
            with patch.object(worker.time, "monotonic", return_value=10) as clock:
                worker.steady_typing(Mock())("101")
                self.assertAlmostEqual(sleep.call_args.args[0], .15)
                clock.return_value += .04
                # Follow write() with native key chords on the same animated buttons.
                keys = [("*",), ("1",)]
                self.assertEqual(list(worker.paced_keys(keys)), keys)
                self.assertAlmostEqual(sleep.call_args.args[0], .11)
                self.assertEqual(sleep.call_count, 2)

    def test_pause_for_pastes(self):
        hotkey = Mock()
        gui = Mock(hotkey=hotkey, PAUSE=.005)
        with patch.object(worker.time, "sleep") as sleep:
            tap = worker.paced_hotkey(gui)
            tap("ctrl", "s")
            tap("ctrl", "v", _pause=False)
            sleep.assert_not_called()
            tap("ctrl", "v")
            sleep.assert_called_once_with(.24 - gui.PAUSE)
        self.assertEqual(hotkey.call_count, 3)


class WarmTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.state = home / "state"
        self.state.mkdir()
        self.runtime = home / "runtime"
        self.runtime.mkdir()
        self.lease = self.runtime / "lease"
        self.lease.touch()
        self.handle = stack.enter_context(self.lease.open("r+b"))
        st = self.lease.stat()
        self.id = f"{st.st_dev}:{st.st_ino}"
        (self.runtime / "display").write_text(":20\nunix:private\n")
        (self.state / "thread-id").write_text("client\n")
        token = "0123456789ab"
        stack.enter_context(patch.dict(os.environ, AGENT_DESKTOP_TOKEN=token, T3CODE_THREAD_ID="client",
                                       DISPLAY=":20", XAUTHORITY="authority"))
        stack.enter_context(patch.multiple(worker, initialized=True, fast_session=True, bound_thread="client",
                                           bound_token=token, bound_state=self.state, lease_path=self.lease,
                                           lease=self.id, bound_display=":20", bound_authority="authority",
                                           bound_session_bus="unix:private", active_lease=lambda: self.handle))
        self.response = (f"Id=agent-desktop@{token}.service\nActiveState=active\nJob=\n\n"
                         f"Id=agent-desktop-handoff@{token}.service\nActiveState=inactive\nJob=\n").encode()
        self.manager = stack.enter_context(patch.object(worker.subprocess, "run"))
        self.manager.return_value = subprocess.CompletedProcess([], 0, self.response)

    def test_first_guard_requires_migration_and_original_lease(self):
        with patch.object(worker, "initialized", False), patch.object(worker, "manager_confirms") as confirm:
            confirm.return_value = False
            self.assertFalse(worker.still_active())
            self.manager.assert_not_called()
            confirm.return_value = True
            self.assertTrue(worker.still_active())
            confirm.assert_called_with(self.runtime.parent, "agent-desktop@0123456789ab.service")
            with patch.object(worker, "lease", "0:0"):
                self.assertFalse(worker.still_active())
            self.assertEqual(confirm.call_count, 2)

    def test_migration_only_targets_sibling_and_checks_result(self):
        unit = "agent-desktop@0123456789ab.service"
        parent = "0::/user.slice/agent-desktops.slice/"
        with patch.object(Path, "write_text", autospec=True) as move, patch.object(Path, "read_text") as read:
            self.assertFalse(worker.join_service("0::/app.slice/manager.service", unit))
            move.assert_not_called()
            read.return_value = parent + "unrelated.service"
            self.assertFalse(worker.join_service(parent + "manager.service", unit))
            read.return_value = parent + unit
            self.assertTrue(worker.join_service(parent + "manager.service", unit))
            move.assert_called_with(Path("/sys/fs/cgroup/user.slice/agent-desktops.slice") / unit / "cgroup.procs",
                                    "0\n")

    def test_manager_changes(self):
        self.assertTrue(worker.still_active())
        for stale in (b"", self.response.replace(b"Job=", b"Job=41"),
                      self.response.replace(b"inactive", b"active"),
                      self.response.replace(b"=active", b"=failed"),
                      self.response.replace(b"handoff", b"unknown")):
            self.manager.return_value = subprocess.CompletedProcess([], 0, stale)
            self.assertFalse(worker.still_active())
        self.manager.side_effect = subprocess.TimeoutExpired("systemctl", 5)
        self.assertFalse(worker.still_active())

    def test_independent_guards_share_only_the_allocation_lock(self):
        with (self.runtime.parent / "agent-desktops.lock").open("ab") as pool:
            fcntl.flock(pool, fcntl.LOCK_SH)
            self.assertTrue(worker.still_active())
            with (self.state / "input.lock").open("ab") as gate:
                fcntl.flock(gate, fcntl.LOCK_SH)
                self.assertFalse(worker.still_active())

    def test_locks_handoff_and_lease(self):
        for file in (self.state / "input.lock", self.runtime.parent / "agent-desktops.lock"):
            with file.open("ab") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                self.assertFalse(worker.still_active())
        marker = self.runtime / "last-handoff"
        marker.touch()
        self.assertFalse(worker.still_active())
        marker.unlink()
        self.assertTrue(worker.still_active())
        self.lease.unlink()
        self.lease.touch()
        self.assertFalse(worker.still_active())
        with self.assertRaisesRegex(RuntimeError, "lease changed"):
            worker.launch_now(("some-app",))

    def test_socket_request_is_not_replayed(self):
        apps = Mock()
        apps.launch_command.return_value = ["google-chrome", "about:blank"]
        apps.request.side_effect = TimeoutError
        with patch.object(worker, "launcher", return_value=apps):
            with self.assertRaises(TimeoutError):
                worker.launch_now(("chrome", "about:blank"))
            apps.request.assert_called_once()
            (self.runtime / "display").write_text(":21\nunix:private\n")
            self.assertFalse(worker.still_active())
            with self.assertRaisesRegex(RuntimeError, "display changed"):
                worker.launch_now(("chrome",))
            apps.request.assert_called_once()

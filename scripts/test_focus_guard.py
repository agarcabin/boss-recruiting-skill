import unittest
from unittest.mock import patch

import capture_control
import focus_guard
import foreground_activity
import workflow_windows


class FocusGuardTests(unittest.TestCase):
    def test_foreground_is_bound_only_for_bound_window(self):
        with patch.object(focus_guard, "_bound_window", return_value=200), \
                patch.object(focus_guard, "_foreground_window", return_value=200):
            self.assertTrue(focus_guard.foreground_is_bound())
        with patch.object(focus_guard, "_bound_window", return_value=200), \
                patch.object(focus_guard, "_foreground_window", return_value=100):
            self.assertFalse(focus_guard.foreground_is_bound())

    def test_boss_foreground_skips_wait(self):
        with patch.object(focus_guard, "_bound_window", return_value=200):
            result = focus_guard.wait_for_safe(
                foreground=lambda: 200,
                last_input_age=lambda: 0,
                composition_visible=lambda: False,
                clock=lambda: 0,
                sleep=lambda _seconds: self.fail("must not wait"),
            )
        self.assertEqual(result["state"], "boss_foreground")

    def test_keyboard_input_no_longer_defers(self):
        with patch.object(focus_guard, "_bound_window", return_value=200):
            result = focus_guard.wait_for_safe(
                foreground=lambda: 100,
                last_input_age=lambda: 0.0,
                composition_visible=lambda: False,
                sleep=lambda _seconds: self.fail("keyboard input must not wait"),
            )
        self.assertEqual(result["state"], "idle")
        self.assertEqual(result["waited_seconds"], 0.0)

    def test_visible_composition_waits_until_it_closes(self):
        now = [0.0]
        visible = [True]

        def advance(seconds):
            now[0] += seconds
            if now[0] >= 1.0:
                visible[0] = False

        with patch.object(focus_guard, "_bound_window", return_value=200):
            result = focus_guard.wait_for_safe(
                foreground=lambda: 100,
                last_input_age=lambda: 99.0,
                composition_visible=lambda: visible[0],
                sleep=advance,
                quiet_seconds=3.0,
            )
        self.assertEqual(result["state"], "idle")
        self.assertGreaterEqual(now[0], 1.0)
        self.assertLess(now[0], 3.0)

    def test_visible_composition_is_capped_at_three_seconds(self):
        now = [0.0]

        def advance(seconds):
            now[0] += seconds

        with patch.object(focus_guard, "_bound_window", return_value=200):
            result = focus_guard.wait_for_safe(
                foreground=lambda: 100,
                composition_visible=lambda: True,
                sleep=advance,
                quiet_seconds=3.0,
            )
        self.assertEqual(result["state"], "idle")
        self.assertGreaterEqual(now[0], 3.0)
        self.assertLessEqual(now[0], 3.2)

    def test_only_background_uia_actions_require_guard(self):
        self.assertTrue(
            focus_guard.requires_guard(
                ["powershell.exe", "-File", "guarded-uia-action.ps1", "-Action", "Invoke"]
            )
        )
        self.assertTrue(
            focus_guard.requires_guard(
                ["powershell.exe", "-File", "guarded-uia-action.ps1", "-Action", "Scroll"]
            )
        )
        self.assertFalse(
            focus_guard.requires_guard(
                ["powershell.exe", "-File", "guarded-uia-action.ps1", "-Action", "Probe"]
            )
        )
        self.assertFalse(
            focus_guard.requires_guard(["powershell.exe", "-File", "workflow-uia.ps1"])
        )

    def test_activity_track_pauses_on_continuous_input(self):
        with patch.object(focus_guard, "requires_guard", return_value=True), \
                patch.object(
                    focus_guard,
                    "wait_for_safe",
                    side_effect=focus_guard.UserTyping("正在输入"),
                ):
            with self.assertRaises(capture_control.CaptureInterrupted):
                with foreground_activity.track(
                    None,
                    "run",
                    ["powershell.exe", "-File", "guarded-uia-action.ps1", "-Action", "Invoke"],
                ):
                    self.fail("guarded action must not run while the user is typing")

    def test_background_uia_query_does_not_restore_foreground(self):
        adapter = object.__new__(workflow_windows.WindowsAdapter)
        adapter.hwnd = 200
        result = type("Result", (), {"returncode": 0, "stdout": '{"state":"ready"}'})()
        with patch.object(workflow_windows.subprocess, "run", return_value=result), \
                patch.object(focus_guard, "restore_foreground") as restore:
            self.assertEqual(adapter.uia3("ensure-recommendation"), {"state": "ready"})
            restore.assert_not_called()


if __name__ == "__main__":
    unittest.main()

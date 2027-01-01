"""Test window-menu behavior and OS target guards without affecting a desktop."""
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch
from action_menu import ActionMenu, ACTIONS, WindowTarget, row_from_y
from gesture_controller import GestureController
from hand_pose import classify
from test_gestures import FakeBackend, POINTER, PINCH, FIST, VOLUME
from window_actions import WindowActions
import config
import os

THUMB = replace(FIST, thumb_up=True, pinch=.85)
DOUBLE = replace(POINTER, fingers=(True,False,False,True))
TARGET = WindowTarget(17,99,"Test editor")


class Desktop(FakeBackend):
    def __init__(self, target=TARGET):
        super().__init__()
        self.target = target
    def get_target_window(self):
        return self.target
    def perform_action(self, action, target):
        self.actions.append(("window",action,target))
        return True, action+" requested"


def point_on(action):
    row = next(i for i,(key,_) in enumerate(ACTIONS) if key == action)
    y = config.MENU_Y_MIN+(row+.5)*(config.MENU_Y_MAX-config.MENU_Y_MIN)/len(ACTIONS)
    return replace(POINTER,index=(.5,y))


class WindowGestureTests(unittest.TestCase):
    def setUp(self):
        self.backend = Desktop()
        self.controller = GestureController(self.backend)
    def open_menu(self):
        self.controller.update(THUMB,0)
        self.controller.update(THUMB,config.MENU_HOLD+.01)
        self.assertTrue(self.controller.menu.active)
    def select(self, action, at):
        point = point_on(action)
        for dt in (0,.3):
            self.controller.update(point,at+dt)
        for dt in (.31,.53):
            self.controller.update(PINCH,at+dt)
    def test_menu_pose_distinct_from_fist(self):
        self.assertEqual(classify(THUMB),"WINDOW MENU")
        self.assertEqual(classify(FIST),"IDLE")
        self.assertEqual(classify(DOUBLE),"DOUBLE CLICK")
    def test_menu_requires_hold(self):
        self.controller.update(THUMB,0)
        self.controller.update(THUMB,.2)
        self.controller.update(FIST,.3)
        self.assertFalse(self.controller.menu.active)
        self.assertFalse(self.backend.actions)
    def test_menu_launch_without_mouse_events(self):
        self.open_menu()
        self.select("NOTEPAD",1)
        self.assertEqual(self.backend.actions,[("window","NOTEPAD",TARGET)])
        self.assertFalse(self.controller.menu.active)
        self.controller.update(PINCH,2)
        self.controller.update(PINCH,3)
        self.assertEqual(len(self.backend.actions),1)
    def test_pinch_mode_toggles_without_desktop_action(self):
        self.open_menu()
        self.select("PINCH_MODE",1)
        self.assertEqual(self.controller.click_count,2)
        self.assertFalse(self.backend.actions)
        for t in (2,2.13,2.20):
            self.controller.update(POINTER,t)
        self.controller.update(PINCH,2.23)
        self.controller.update(PINCH,2.30)
        self.assertEqual([a for a in self.backend.actions if a[0]=="click"],[("click",2)])
    def test_close_two_separate_confirmations(self):
        self.open_menu()
        self.select("CLOSE",1)
        self.assertTrue(self.controller.menu.active)
        self.assertFalse(self.backend.actions)
        self.assertIsNotNone(self.controller.menu.confirm_until)
        self.controller.update(PINCH,1.9)
        self.assertFalse(self.backend.actions)
        self.select("CLOSE",2.0)
        self.assertEqual(self.backend.actions,[("window","CLOSE",TARGET)])
        self.assertFalse(self.controller.menu.active)
    def test_close_without_target_is_blocked(self):
        self.backend.target=None
        self.open_menu()
        self.select("CLOSE",1)
        self.assertFalse(self.backend.actions)
        self.assertFalse(self.controller.menu.active)
    def test_close_confirmation_disarmed_after_hand_loss(self):
        self.open_menu()
        self.select("CLOSE",1)
        self.controller.update(None,1.6)
        self.assertFalse(self.controller.menu.active)
        self.assertFalse(self.backend.actions)
        self.controller.update(PINCH,1.7)
        self.controller.update(PINCH,2)
        self.assertFalse(self.backend.actions)
    def test_close_confirmation_expires(self):
        self.open_menu()
        self.select("CLOSE",1)
        expiry=self.controller.menu.confirm_until
        self.controller.update(PINCH,expiry+.01)
        self.assertFalse(self.backend.actions)
        self.select("CLOSE",expiry+.2)
        self.assertFalse(self.backend.actions)
        self.assertIsNotNone(self.controller.menu.confirm_until)
    def test_fist_cancels_menu(self):
        self.open_menu()
        self.controller.update(FIST,1)
        self.assertFalse(self.backend.actions)
        self.controller.update(FIST,1+config.MENU_CANCEL_HOLD+.01)
        self.assertFalse(self.controller.menu.active)
        self.assertFalse(self.backend.actions)
    def test_menu_ignores_other_control_poses(self):
        self.open_menu()
        self.controller.update(VOLUME,1)
        self.controller.update(VOLUME,1.3)
        self.assertFalse(self.backend.actions)
        self.assertTrue(self.controller.menu.active)
    def test_pause_cancels_menu(self):
        self.open_menu()
        self.select("CLOSE",1)
        self.controller.pause(True)
        self.assertFalse(self.controller.menu.active)
        self.assertFalse(self.backend.actions)
    def test_pinching_without_hover_cannot_select(self):
        self.open_menu()
        self.controller.update(PINCH,1)
        self.controller.update(PINCH,2)
        self.assertFalse(self.backend.actions)
    def test_move_before_pinch_to_new_row_requires_hold(self):
        self.open_menu()
        for t in (1,1.3):
            self.controller.update(point_on("START"),t)
        self.controller.update(point_on("EXPLORER"),1.31)
        for t in (1.4,1.7):
            self.controller.update(PINCH,t)
        self.assertFalse(self.backend.actions)
    def test_menu_absolute_timeout(self):
        self.open_menu()
        self.controller.update(THUMB,config.MENU_HOLD+config.MENU_TIMEOUT+.1)
        self.assertFalse(self.controller.menu.active)
        self.assertFalse(self.backend.actions)
    def test_pointer_then_double_click_once(self):
        for t in (0,.13,.20):
            self.controller.update(POINTER,t)
        for t in (.21,.62,1,2):
            self.controller.update(DOUBLE,t)
        self.assertEqual([a for a in self.backend.actions if a[0]=="click"],[("click",2)])
    def test_double_click_requires_pointing_first(self):
        for t in (0,.5,1):
            self.controller.update(DOUBLE,t)
        self.assertFalse(self.backend.actions)
    def test_double_click_cannot_fire_during_drag(self):
        for t in (0,.13,.20):
            self.controller.update(POINTER,t)
        self.controller.update(PINCH,.23)
        self.controller.update(PINCH,.31)
        self.controller.update(DOUBLE,.4)
        self.controller.update(DOUBLE,1.0)
        self.assertEqual([a for a in self.backend.actions if a[0] in ("down","up","click")],[("down",),("up",)])
    def test_all_menu_rows(self):
        for i,(action,_) in enumerate(ACTIONS):
            self.assertEqual(row_from_y(point_on(action).index[1]),i)
        self.assertIsNone(row_from_y(-.1))
        self.assertIsNone(row_from_y(1.0))


class TargetGuardTests(unittest.TestCase):
    def setUp(self):
        # Skip Windows DLL construction and inject an isolated fake Win32 surface.
        self.adapter = WindowActions.__new__(WindowActions)
        self.adapter.keyboard = Mock()
        self.adapter.user32 = Mock()
        self.adapter.user32.GetForegroundWindow.return_value = TARGET.handle
        self.adapter._ordinary = Mock(return_value=True)
        self.adapter._pid = Mock(side_effect=lambda handle: TARGET.pid if handle==TARGET.handle else 123)
        self.adapter._title = Mock(return_value=TARGET.title)
    def test_close_uses_graceful_wm_close(self):
        self.adapter.user32.PostMessageW.return_value = 1
        ok,_=self.adapter.perform_action("CLOSE",TARGET)
        self.assertTrue(ok)
        self.adapter.user32.PostMessageW.assert_called_once_with(TARGET.handle,0x0010,0,0)
    def test_changed_focus_blocks_close(self):
        self.adapter.user32.GetForegroundWindow.return_value=88
        ok,_=self.adapter.perform_action("CLOSE",TARGET)
        self.assertFalse(ok)
        self.adapter.user32.PostMessageW.assert_not_called()
    def test_changed_title_blocks_close(self):
        self.adapter._title.return_value="Other document"
        ok,_=self.adapter.perform_action("CLOSE",TARGET)
        self.assertFalse(ok)
        self.adapter.user32.PostMessageW.assert_not_called()
    def test_reused_handle_with_different_pid_blocked(self):
        self.adapter._pid.side_effect=lambda _: TARGET.pid+1
        ok,_=self.adapter.perform_action("CLOSE",TARGET)
        self.assertFalse(ok)
        self.adapter.user32.PostMessageW.assert_not_called()
    def test_minimize_maximize_restore(self):
        self.adapter.user32.ShowWindowAsync.return_value=1
        self.assertTrue(self.adapter.perform_action("MINIMIZE",TARGET)[0])
        self.adapter.user32.ShowWindowAsync.assert_called_with(TARGET.handle,6)
        self.adapter.user32.IsZoomed.return_value=0
        self.assertTrue(self.adapter.perform_action("MAXIMIZE",TARGET)[0])
        self.adapter.user32.ShowWindowAsync.assert_called_with(TARGET.handle,3)
        self.adapter.user32.IsZoomed.return_value=1
        self.assertTrue(self.adapter.perform_action("MAXIMIZE",TARGET)[0])
        self.adapter.user32.ShowWindowAsync.assert_called_with(TARGET.handle,9)
    def test_preview_focus_still_checks_original_target(self):
        self.adapter.user32.GetForegroundWindow.return_value=88
        self.adapter._pid.side_effect=lambda hwnd: TARGET.pid if hwnd==TARGET.handle else os.getpid()
        self.adapter.user32.PostMessageW.return_value=1
        self.assertTrue(self.adapter.perform_action("CLOSE",TARGET)[0])
    def test_fixed_application_launch(self):
        with patch("window_actions.subprocess.Popen") as launch:
            ok,_=self.adapter.perform_action("NOTEPAD",None)
            self.assertTrue(ok)
            args,kwargs=launch.call_args
            self.assertTrue(args[0][0].endswith("notepad.exe"))
            self.assertFalse(kwargs["shell"])
    def test_start_and_switch_are_explicit_keyboard_commands(self):
        self.assertTrue(self.adapter.perform_action("START",None)[0])
        self.adapter.keyboard.press.assert_called_once_with("win")
        self.assertTrue(self.adapter.perform_action("SWITCH",None)[0])
        self.adapter.keyboard.hotkey.assert_called_once_with("alt","tab")
    def test_unsupported_action_rejected(self):
        self.assertFalse(self.adapter.perform_action("SHUTDOWN",TARGET)[0])
        self.adapter.user32.PostMessageW.assert_not_called()
    def test_failsafe_checked_before_action(self):
        self.adapter.keyboard.failSafeCheck.side_effect=RuntimeError("failsafe")
        with self.assertRaises(RuntimeError):
            self.adapter.perform_action("CLOSE",TARGET)
        self.adapter.user32.PostMessageW.assert_not_called()


if __name__=="__main__":
    unittest.main()

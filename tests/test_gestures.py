import unittest
from dataclasses import replace
import config
from hand_pose import HandPose, classify
from cursor_smoothing import CursorSmoother, screen_position
from gesture_controller import GestureController

POINTER = HandPose((True, False, False, False), (.50, .50), .50, .65, True)
PINCH = replace(POINTER, fingers=(False,False,False,False), pinch=.16)
FIST = replace(PINCH, index_reachable=False)
SCROLL = replace(POINTER, fingers=(True,True,False,False))
VOLUME = replace(POINTER, fingers=(True,True,True,False))
BRIGHTNESS = replace(POINTER, fingers=(True,True,True,True))

class FakeBackend:
    def __init__(self):
        self.actions = []
        self.levels = {"VOLUME": 50, "BRIGHTNESS": 50}
    def screen_size(self): return (1920,1080)
    def move(self,x,y): self.actions.append(("move",x,y))
    def click(self,count=1): self.actions.append(("click",count))
    def mouse_down(self): self.actions.append(("down",))
    def mouse_up(self): self.actions.append(("up",))
    def right_click(self): self.actions.append(("right",))
    def scroll(self,steps): self.actions.append(("scroll",steps))
    def get_level(self,mode): return self.levels[mode]
    def set_level(self,mode,value):
        self.actions.append((mode,value))
        self.levels[mode] = value
        return True

class GestureTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.controller = GestureController(self.backend)
    def update(self,pose,t): return self.controller.update(pose,t)
    def arm(self, t=0):
        for dt in [0,.13,.20]:
            self.update(POINTER,t+dt)
    def clicks(self): return [a for a in self.backend.actions if a[0] in ("click","down","up")]
    def test_fist_never_actuates(self):
        self.arm()
        before = list(self.backend.actions)
        self.update(FIST,.25)
        self.update(FIST,2)
        self.assertEqual(self.backend.actions,before)
    def test_empty_hand_immediate_stop(self):
        self.arm()
        self.update(PINCH,.23)
        before = list(self.backend.actions)
        self.update(None,.33)
        self.update(PINCH,.40)
        self.update(PINCH,.60)
        self.assertEqual(before,self.backend.actions)
    def test_single_pinch_and_freeze(self):
        self.arm()
        count = len(self.backend.actions)
        self.update(PINCH,.23)
        self.update(PINCH,.30)
        self.update(PINCH,2)
        self.assertEqual([a for a in self.backend.actions[count:] if a[0] != "move"],[("down",)])
    def test_release_rearms(self):
        self.arm()
        self.update(PINCH,.23)
        self.update(PINCH,.30)
        self.update(POINTER,.33)
        self.update(POINTER,.40)
        self.update(PINCH,.43)
        self.update(PINCH,.50)
        self.assertEqual(self.clicks(),[("down",),("up",),("down",)])
    def test_right_click_once_per_pose(self):
        right = replace(POINTER, fingers=(True,False,True,False))
        for t in (0,.31,.6,1): self.update(right,t)
        self.assertEqual(self.backend.actions,[("right",)])
        self.update(None,1.1)
        self.update(right,1.2)
        self.update(right,1.51)
        self.assertEqual(self.backend.actions,[("right",),("right",)])
    def test_drag_and_release_on_tracking_loss(self):
        self.arm()
        self.update(PINCH,.23)
        self.update(PINCH,.30)
        self.update(replace(PINCH,index=(.65,.55)),.40)
        self.update(None,.5)
        self.assertEqual(self.backend.actions[-1],("up",))
        self.assertFalse(self.controller.button_down)
    def test_pause_releases_mouse(self):
        self.arm()
        self.update(PINCH,.23)
        self.update(PINCH,.30)
        self.controller.pause(True)
        self.assertEqual(self.backend.actions[-1],("up",))
    def test_double_click_mode(self):
        self.controller.click_count=2
        self.arm()
        self.update(PINCH,.23)
        self.update(PINCH,.30)
        self.assertEqual(self.clicks(),[("click",2)])
    def test_pinching_without_open_pose_cannot_click(self):
        for t in (0,.2,.4,1):
            self.update(PINCH,t)
        self.assertFalse(self.backend.actions)
    def test_transient_volume_no_action(self):
        self.arm()
        self.update(VOLUME,.3)
        self.update(replace(VOLUME,palm_y=.1),.4)
        self.update(FIST,.5)
        self.assertFalse(any(a[0]=="VOLUME" for a in self.backend.actions))
    def test_volume_relative_and_clamped(self):
        self.update(VOLUME,0)
        self.update(VOLUME,.31)
        self.assertFalse(self.backend.actions)
        self.update(replace(VOLUME,palm_y=.32),.60)
        self.assertEqual(self.backend.actions,[("VOLUME",100)])
        self.update(replace(VOLUME,palm_y=.95),.95)
        self.assertEqual(self.backend.actions[-1],("VOLUME",0))
    def test_brightness_minimum(self):
        self.update(BRIGHTNESS,0)
        self.update(BRIGHTNESS,.31)
        self.update(replace(BRIGHTNESS,palm_y=.95),.60)
        self.assertEqual(self.backend.actions,[("BRIGHTNESS",config.MIN_BRIGHTNESS)])
    def test_scroll_direction_and_cancel(self):
        self.update(SCROLL,0)
        self.update(SCROLL,.31)
        self.update(replace(SCROLL,palm_y=.44),.4)
        self.assertGreater(self.backend.actions[-1][1],0)
        self.update(replace(SCROLL,palm_y=.58),.5)
        self.assertLess(self.backend.actions[-1][1],0)
        before = list(self.backend.actions)
        self.update(None,.6)
        self.update(SCROLL,.7)
        self.update(SCROLL,1.01)
        self.assertEqual(self.backend.actions,before)
    def test_pause_requires_rearm(self):
        self.arm()
        self.controller.pause(True)
        count = len(self.backend.actions)
        self.update(PINCH,1)
        self.controller.pause(False)
        self.update(PINCH,2)
        self.update(PINCH,3)
        self.assertEqual(count,len(self.backend.actions))
    def test_unavailable_hardware_safe(self):
        self.backend.levels["BRIGHTNESS"]=None
        self.update(BRIGHTNESS,0)
        self.update(BRIGHTNESS,.31)
        self.update(replace(BRIGHTNESS,palm_y=.9),.61)
        self.assertEqual(self.controller.message,"Brightness unavailable")
        self.assertFalse(self.backend.actions)
    def test_screen_mapping_clamped(self):
        self.assertEqual(screen_position((-1,-1),1920,1080),(3,3))
        self.assertEqual(screen_position((2,2),1920,1080),(1916,1076))
    def test_smoothing_and_reset(self):
        smoothing=CursorSmoother()
        self.assertEqual(smoothing.update(300,300,0),(300,300))
        self.assertEqual(smoothing.update(301,301,.03),(300,300))
        x,y=smoothing.update(1000,1000,.06)
        self.assertTrue(300<x<1000)
        smoothing.reset()
        self.assertEqual(smoothing.update(700,700,.1),(700,700))
    def test_pose_mapping(self):
        for pose,mode in [(None,"NO HAND"),(FIST,"IDLE"),(PINCH,"CURSOR"),
                          (POINTER,"CURSOR"),(replace(POINTER,fingers=(True,False,True,False)),"RIGHT CLICK"),(SCROLL,"SCROLL"),(VOLUME,"VOLUME"),
                          (BRIGHTNESS,"BRIGHTNESS")]:
            self.assertEqual(classify(pose),mode)

if __name__=="__main__":
    unittest.main()

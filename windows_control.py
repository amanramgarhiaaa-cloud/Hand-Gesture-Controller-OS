"""Windows control adapters. Brightness/volume failures do not disable the cursor."""
import pyautogui
import config
from window_actions import WindowActions

class WindowsControl:
    def __init__(self):
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.0
        self._screen = tuple(pyautogui.size())
        self.windows = WindowActions(pyautogui)
        self.volume = None
        self.brightness = None
        try:
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            device = AudioUtilities.GetSpeakers()
            # Newer pycaw wraps the endpoint; older versions use Activate.
            if hasattr(device, "EndpointVolume"):
                self.volume = device.EndpointVolume
            else:
                from ctypes import cast, POINTER
                from comtypes import CLSCTX_ALL
                self.volume = cast(device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None),
                                   POINTER(IAudioEndpointVolume))
        except Exception as exc:
            print(f"Volume unavailable: {exc}")
        try:
            import screen_brightness_control as sbc
            self.brightness = sbc
        except Exception as exc:
            print(f"Brightness unavailable: {exc}")

    def screen_size(self):
        return self._screen

    def move(self, x, y):
        pyautogui.moveTo(x, y)

    def click(self, count=1):
        pyautogui.click(clicks=count, interval=0.08 if count == 2 else 0)

    def mouse_down(self):
        pyautogui.mouseDown(button="left")

    def mouse_up(self):
        # Release even if the physical pointer is in a failsafe corner.
        # The public mouseUp still checks the failsafe, so temporarily disable
        # it only for this release operation.
        try:
            pyautogui.FAILSAFE = False
            pyautogui.mouseUp(button="left")
        finally:
            pyautogui.FAILSAFE = True

    def right_click(self):
        pyautogui.rightClick()

    def scroll(self, steps):
        pyautogui.scroll(steps)

    def get_target_window(self):
        return self.windows.get_target_window()

    def perform_action(self, action, target):
        return self.windows.perform_action(action, target)

    def get_level(self, mode):
        try:
            if mode == "VOLUME" and self.volume is not None:
                return round(100*self.volume.GetMasterVolumeLevelScalar())
            if mode == "BRIGHTNESS" and self.brightness is not None:
                return int(self.brightness.get_brightness(display=config.BRIGHTNESS_DISPLAY)[0])
        except Exception as exc:
            print(f"{mode.title()} unavailable: {exc}")
        return None

    def set_level(self, mode, value):
        try:
            if mode == "VOLUME" and self.volume is not None:
                self.volume.SetMasterVolumeLevelScalar(value/100, None)
                return True
            if mode == "BRIGHTNESS" and self.brightness is not None:
                self.brightness.set_brightness(max(config.MIN_BRIGHTNESS, value),
                                               display=config.BRIGHTNESS_DISPLAY)
                return True
        except Exception as exc:
            print(f"{mode.title()} unavailable: {exc}")
        return False

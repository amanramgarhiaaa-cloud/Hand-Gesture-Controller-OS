"""Safe backend for previewing recognition without changing the desktop."""
from action_menu import WindowTarget


class SimulatedControl:
    def __init__(self):
        self.levels = {"VOLUME": 50, "BRIGHTNESS": 50}

    def screen_size(self):
        return (1920, 1080)

    def move(self, x, y):
        pass  # The preview shows the gesture; no physical cursor is moved.

    def mouse_down(self):
        print("[simulation] left down")

    def mouse_up(self):
        print("[simulation] left up")

    def click(self, count=1):
        print(f"[simulation] click x{count}")

    def right_click(self):
        print("[simulation] right click")

    def scroll(self, steps):
        print(f"[simulation] scroll {steps}")

    def get_target_window(self):
        return WindowTarget(1, 100, "Sample app (simulation)")

    def perform_action(self, action, target):
        print(f"[simulation] {action}: {target.title if target else 'no target'}")
        return True, f"Simulated {action.lower()}"

    def get_level(self, mode):
        return self.levels[mode]

    def set_level(self, mode, value):
        self.levels[mode] = value
        print(f"[simulation] {mode} {value}%")
        return True

"""Hands-free command palette and close confirmation, independent of Windows."""
from dataclasses import dataclass
import config


@dataclass(frozen=True)
class WindowTarget:
    handle: int
    pid: int
    title: str


# Keep identifiers fixed: the OS adapter supports only this allowlist.
ACTIONS = (
    ("START", "Open Start menu"),
    ("NOTEPAD", "Open Notepad"),
    ("CALCULATOR", "Open Calculator"),
    ("EXPLORER", "Open File Explorer"),
    ("SWITCH", "Switch app (Alt+Tab)"),
    ("PINCH_MODE", "Toggle single / double pinch"),
    ("MINIMIZE", "Minimize active window"),
    ("MAXIMIZE", "Maximize / restore window"),
    ("CLOSE", "Close active window"),
)
TARGET_ACTIONS = frozenset(("MINIMIZE", "MAXIMIZE", "CLOSE"))


def row_from_y(y):
    """Match the same normalized camera bands that the preview draws."""
    if not config.MENU_Y_MIN <= y < config.MENU_Y_MAX:
        return None
    return min(len(ACTIONS) - 1, int((y - config.MENU_Y_MIN) /
               (config.MENU_Y_MAX - config.MENU_Y_MIN) * len(ACTIONS)))


class ActionMenu:
    def __init__(self, backend):
        self.backend = backend
        self.cancel()

    def cancel(self):
        self.active = False
        self.target = None
        self.selected = None
        self.hover_since = None
        self.armed = False
        self.latched = False
        self.pinch_since = None
        self.idle_since = None
        self.confirm_until = None
        self.started = 0
        self.message = ""
        self.result = ""
        self.result_action = None

    def open(self, now):
        self.cancel()
        self.active = True
        self.started = now
        self.target = self.backend.get_target_window()
        self.message = "Point at a row, then pinch to select"

    def _finish(self, message):
        self.active = False
        self.confirm_until = None
        self.result = message
        self.message = message
        return False

    def update(self, pose, raw, now):
        if not self.active:
            return False
        if pose is None or now - self.started >= config.MENU_TIMEOUT:
            return self._finish("Menu cancelled")
        if self.confirm_until is not None and now >= self.confirm_until:
            self.confirm_until = None
            self.armed = False
            self.hover_since = None
            self.pinch_since = None
            self.latched = True  # require a fresh open pose after expiry
        if raw != "CURSOR":
            self.selected = None
            self.armed = False
            self.hover_since = self.pinch_since = None
            self.confirm_until = None
            self.latched = False
            if raw == "WINDOW MENU":
                self.idle_since = None
                self.message = "Point at a row, then pinch"
            else:
                if self.idle_since is None:
                    self.idle_since = now
                if now - self.idle_since >= config.MENU_CANCEL_HOLD:
                    return self._finish("Menu cancelled")
                self.message = "Idle - hold fist to cancel"
            return True
        self.idle_since = None
        opened = pose.fingers[0] and pose.pinch >= config.PINCH_OPEN
        closed = pose.index_reachable and pose.pinch <= config.PINCH_CLOSE
        if opened:
            self.pinch_since = None
            row = row_from_y(pose.index[1])
            if row != self.selected or self.hover_since is None:
                self.selected = row
                self.hover_since = now
                self.armed = False
            if row is None:
                self.confirm_until = None
                self.message = "Point inside a menu row"
                return True
            action = ACTIONS[row][0]
            if action != "CLOSE":
                self.confirm_until = None
            if now - self.hover_since >= config.MENU_SELECT_HOLD:
                self.armed = True
                self.latched = False
            if action == "CLOSE" and self.confirm_until is not None:
                self.message = "Confirm close: pinch again"
            elif self.armed:
                self.message = "Pinch to select"
            else:
                self.message = "Hold pointer on the row"
            return True
        if self.latched:
            return True
        if not closed:
            self.pinch_since = None
            return True
        if not self.armed or self.selected is None:
            self.pinch_since = None
            return True
        if self.pinch_since is None:
            self.pinch_since = now
            return True
        if now - self.pinch_since < config.MENU_PINCH_HOLD:
            return True
        action, label = ACTIONS[self.selected]
        if action in TARGET_ACTIONS and self.target is None:
            return self._finish("Focus a normal app window first")
        if action == "CLOSE" and self.confirm_until is None:
            self.confirm_until = now + config.MENU_CLOSE_CONFIRM_TIMEOUT
            self.latched = True
            self.armed = False
            self.hover_since = self.pinch_since = None
            self.message = "Release, then pinch CLOSE again"
            return True
        if action == "PINCH_MODE":
            self.result_action = action
            return self._finish("Pinch mode changed")
        ok, message = self.backend.perform_action(action, self.target)
        return self._finish(message if message else (label if ok else "Action unavailable"))

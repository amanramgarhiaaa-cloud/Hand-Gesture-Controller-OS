"""Timed gesture state machine. The backend owns all OS interaction."""
import time
import config
from cursor_smoothing import CursorSmoother, screen_position
from hand_pose import classify
from action_menu import ActionMenu


class GestureController:
    def __init__(self, backend):
        self.backend = backend
        self.smoother = CursorSmoother()
        self.paused = False
        self.click_count = 1
        self.button_down = False
        self.menu = ActionMenu(backend)
        self.notice = ''
        self.notice_until = 0.0
        self.reset()

    def _release(self):
        if self.button_down:
            try:
                self.backend.mouse_up()
            finally:
                self.button_down = False

    def reset(self):
        self._release()
        self.menu.cancel()
        self.double_allowed = False
        self.double_fired = False
        self.mode = "IDLE"
        self.candidate = None
        self.candidate_since = 0
        self.smoother.reset()
        self.pinch_armed = False
        self.pinch_latched = False
        self.close_since = self.open_since = None
        self.scroll_y = None
        self.level_anchor = self.level_start = self.level = None
        self.last_level_time = float("-inf")
        self.drag_anchor = None
        self.last_point = None
        self.right_fired = False
        self.message = "Ready"
        self.last_action = ""

    def pause(self, paused=True):
        self.reset()
        self.paused = paused
        self.message = "Paused" if paused else "Ready"

    def update(self, pose, now=None):
        now = time.monotonic() if now is None else now
        if self.paused:
            self.message = "Paused"
            return "PAUSED"
        raw = classify(pose)
        if self.menu.active:
            if self.menu.update(pose, raw, now):
                self.mode = "WINDOW MENU"
                self.message = self.menu.message
                return self.mode
            message = self.menu.result
            if self.menu.result_action == "PINCH_MODE":
                self.click_count = 3 - self.click_count
                message = "Double-click pinch mode" if self.click_count == 2 else "Single-click and drag mode"
            self.reset()
            self.message = message
            self.notice = message
            self.notice_until = now + 3.0
            return "IDLE"
        if raw in ("NO HAND", "IDLE"):
            self.reset()
            self.message = "No hand - stopped" if pose is None else "Idle - no action"
            return raw
        if raw != self.candidate:
            # Release a held mouse button immediately on any pose change.
            can_double = (self.mode == "CURSOR" and self.pinch_armed and not self.button_down)
            self.reset()
            self.double_allowed = can_double if raw == "DOUBLE CLICK" else False
            self.candidate = raw
            self.candidate_since = now
        hold = {"CURSOR": config.POINTER_HOLD, "DOUBLE CLICK": config.DOUBLE_CLICK_HOLD,
                "WINDOW MENU": config.MENU_HOLD}.get(raw, config.MODE_HOLD)
        if now - self.candidate_since < hold:
            self.message = f"Hold {raw.lower()} pose"
            return "WAITING"
        if self.mode != raw:
            self.mode = raw
            if raw == "WINDOW MENU":
                self.menu.open(now)
                self.message = self.menu.message
                return raw
            if raw == "SCROLL":
                self.scroll_y = pose.palm_y
            elif raw in ("VOLUME", "BRIGHTNESS"):
                self.level_anchor = pose.palm_y
                self.level_start = self.backend.get_level(raw)
                self.level = self.level_start
        if raw == "CURSOR":
            self._cursor(pose, now)
        elif raw == "DOUBLE CLICK":
            if self.double_allowed and not self.double_fired:
                self.backend.click(2)
                self.double_fired = True
                self.last_action = "Double click"
            self.message = "Double click sent" if self.double_fired else "Point first, then show index + pinky"
        elif raw == "RIGHT CLICK":
            if not self.right_fired:
                self.backend.right_click()
                self.right_fired = True
            self.message = "Right clicked - change pose to repeat"
        elif raw == "SCROLL":
            self._scroll(pose)
        else:
            self._adjust_level(pose, now)
        return raw

    def _cursor(self, pose, now):
        closed = pose.pinch <= config.PINCH_CLOSE and pose.index_reachable
        opened = pose.pinch >= config.PINCH_OPEN and pose.fingers[0]
        if self.pinch_latched:
            self.message = "Dragging" if self.button_down else "Click - release to rearm"
            if opened:
                if self.open_since is None:
                    self.open_since = now
                if now - self.open_since >= config.PINCH_RELEASE_HOLD:
                    self._release()
                    self.pinch_latched = False
                    self.pinch_armed = True
                    self.close_since = self.open_since = None
                    self.message = "Cursor ready"
            else:
                self.open_since = None
            # Use palm displacement during a drag to avoid fingertip motion
            # caused by closing the pinch.
            if self.button_down and not opened and self.drag_anchor:
                self._drag(pose, now)
            return
        if closed:
            self.open_since = None
            self.message = "Pinch transition - cursor frozen"
            if self.pinch_armed:
                if self.close_since is None:
                    self.close_since = now
                elif now - self.close_since >= config.PINCH_HOLD:
                    if self.click_count == 2:
                        self.backend.click(2)
                    else:
                        self.backend.mouse_down()
                        self.button_down = True
                        self.drag_anchor = (self._palm(pose), self.last_point)
                        self.smoother.reset()
                    self.pinch_latched = True
                    self.pinch_armed = False
                    self.last_action = "Double click" if self.click_count == 2 else "Mouse down"
                    self.message = "Double clicked - release to rearm" if self.click_count == 2 else "Pinch held - move to drag"
            return
        self.close_since = None
        if opened:
            if self.open_since is None:
                self.open_since = now
            if now - self.open_since >= config.PINCH_RELEASE_HOLD:
                self.pinch_armed = True
            self._move(pose, now)
            self.message = "Cursor ready"
        else:
            self.open_since = None
            self.message = "Pinch transition - cursor frozen"

    def _move(self, pose, now):
        w, h = self.backend.screen_size()
        target = screen_position(pose.index, w, h)
        self.last_point = self.smoother.update(*target, now)
        self.backend.move(*self.last_point)

    @staticmethod
    def _palm(pose):
        return (pose.palm_x if pose.palm_x is not None else pose.index[0], pose.palm_y)

    def _drag(self, pose, now):
        palm, origin = self.drag_anchor
        if origin is None:
            return
        current = self._palm(pose)
        w, h = self.backend.screen_size()
        x = max(3, min(w-4, origin[0] + (current[0]-palm[0])*w/(1-2*config.CURSOR_MARGIN_X)))
        y = max(3, min(h-4, origin[1] + (current[1]-palm[1])*h/(1-2*config.CURSOR_MARGIN_Y)))
        self.last_point = self.smoother.update(x, y, now)
        self.backend.move(*self.last_point)

    def _scroll(self, pose):
        delta = self.scroll_y - pose.palm_y
        steps = int(delta / config.SCROLL_STEP)
        steps = max(-config.SCROLL_MAX_PER_FRAME, min(config.SCROLL_MAX_PER_FRAME, steps))
        if steps:
            self.backend.scroll(steps)
            self.scroll_y += steps * config.SCROLL_STEP
            self.last_action = "Scroll up" if steps > 0 else "Scroll down"
        self.message = "Move hand up/down to scroll"

    def _adjust_level(self, pose, now):
        if self.level_start is None:
            self.message = f"{self.mode.title()} unavailable"
            return
        delta = self.level_anchor - pose.palm_y
        self.message = f"{self.mode.title()}: {self.level}% | move hand up/down"
        if abs(delta) < config.LEVEL_DEAD_ZONE:
            if self.level == self.level_start:
                return
            delta = 0
        floor = config.MIN_BRIGHTNESS if self.mode == "BRIGHTNESS" else 0
        target = max(floor, min(100, round(self.level_start + 100*delta/config.LEVEL_TRAVEL)))
        if abs(target-self.level) < config.LEVEL_STEP or now-self.last_level_time < config.LEVEL_UPDATE_INTERVAL:
            return
        self.last_level_time = now
        if self.backend.set_level(self.mode, target):
            self.level = target
            self.last_action = f"{self.mode.title()} {target}%"
            self.message = f"{self.mode.title()}: {target}% | move hand up/down"
        else:
            self.level_start = None
            self.message = f"{self.mode.title()} unavailable"

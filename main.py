"""Launch GestureOS on Windows. Camera processing stays local."""
import os
import argparse
import time
import ctypes
import config
from action_menu import ACTIONS, TARGET_ACTIONS

WINDOW = "GestureOS 4.0"
COL_BG = (23, 20, 18)
COL_PANEL = (33, 29, 25)
COL_TEXT = (231, 224, 214)
COL_MUTED = (164, 157, 145)
COL_ACCENT = (221, 211, 83)

class GlobalKeys:
    """Poll Windows key state for pause/quit even when another app has focus."""
    def __init__(self):
        self.previous = set()
        self.fn = ctypes.windll.user32.GetAsyncKeyState if os.name == "nt" else None

    def poll(self):
        held = set()
        if self.fn:
            down = lambda vk: bool(self.fn(vk) & 0x8000)
            if down(0x11) and down(0x12):  # Control and Alt
                if down(ord("P")):
                    held.add("pause")
                if down(ord("Q")):
                    held.add("quit")
                if down(ord("M")):
                    held.add("menu")
        pressed = held - self.previous
        self.previous = held
        return pressed

def render(cv2, np, frame, pose, controller, mode, fps, guide):
    h, w = frame.shape[:2]
    # Show the active cursor mapping rectangle, not an arbitrary tracking boundary.
    mx, my = round(w*config.CURSOR_MARGIN_X), round(h*config.CURSOR_MARGIN_Y)
    cv2.rectangle(frame, (mx, my), (w-mx, h-my), (145, 145, 145), 1)
    sidebar = 330 if guide else 0
    canvas = np.full((max(h, 590)+95, w+sidebar, 3), COL_BG, dtype=np.uint8)
    canvas[55:55+h, :w] = frame

    def label(text, x, y, size=.52, color=COL_TEXT, weight=1):
        cv2.putText(canvas, text, (x,y), cv2.FONT_HERSHEY_SIMPLEX, size, color, weight, cv2.LINE_AA)

    label("GESTURE OS  /  4.0", 16, 30, .68, COL_ACCENT, 2)
    fps_label = f"{fps:.1f} FPS"
    label(fps_label, max(245, w-125), 30, .56, COL_MUTED)
    y = 55+h+24
    label(f"{mode}  |  {controller.message}", 12, y, .46,
          COL_ACCENT if mode not in ("IDLE","NO HAND","PAUSED") else COL_MUTED)
    if guide:
        cv2.rectangle(canvas, (w,55), (w+sidebar,canvas.shape[0]), COL_PANEL, -1)
        x = w+17
        label("HAND CONTROLS", x, 81, .58, COL_ACCENT, 2)
        rows = [
            ("INDEX", "Move mouse"),
            ("THUMB + INDEX PINCH", "Click / hold and move to drag"),
            ("INDEX + PINKY", "Point first, then double click"),
            ("INDEX + RING", "Right click once per pose"),
            ("INDEX + MIDDLE", "Move hand up/down to scroll"),
            ("THREE FINGERS", "Index + middle + ring: volume"),
            ("FOUR FINGERS", "All except thumb: brightness"),
            ("THUMBS UP", "Hold to open the action menu"),
            ("FIST / NO HAND", "Idle / cancel menu"),
        ]
        for i,(heading,detail) in enumerate(rows):
            yy = 108+i*42
            label(heading,x,yy,.44,COL_TEXT,1)
            label(detail,x,yy+19,.42,COL_MUTED)
        y = 498
        label("Ctrl+Alt+P  Pause / resume", x, y, .43, COL_ACCENT)
        label("Ctrl+Alt+Q  Quit", x, y+20, .43, COL_ACCENT)
        label("G Guide | R Reset | D Click mode", x, y+40, .42, COL_MUTED)
        label(f"Pinch: {'double' if controller.click_count == 2 else 'single'} click", x, y+60, .44, COL_ACCENT)
        label("Ctrl+Alt+M  Menu (backup)", x, y+80, .43, COL_MUTED)
        if pose:
            label(f"Pinch ratio: {pose.pinch:.2f}", x, y+100, .44, COL_MUTED)
    if not controller.menu.active and time.monotonic() < controller.notice_until:
        label(controller.notice, 12, 55+h+46, .45, COL_ACCENT)
    if controller.menu.active:
        menu = controller.menu
        area = canvas[55:55+h, :w]
        overlay = area.copy()
        cv2.rectangle(overlay, (0, 0), (w-1, h-1), COL_BG, -1)
        cv2.addWeighted(overlay, .82, area, .18, 0, area)
        step = (config.MENU_Y_MAX-config.MENU_Y_MIN)/len(ACTIONS)
        for i, (action, caption) in enumerate(ACTIONS):
            top = 55+round(h*(config.MENU_Y_MIN+i*step))
            bottom = 55+round(h*(config.MENU_Y_MIN+(i+1)*step))
            selected = i == menu.selected
            enabled = action not in TARGET_ACTIONS or menu.target is not None
            fill = (47, 63, 54) if selected and menu.armed else (52, 45, 33) if selected else COL_PANEL
            cv2.rectangle(canvas, (14, top+2), (w-15, bottom-2), fill, -1)
            color = COL_ACCENT if selected else COL_TEXT if enabled else COL_MUTED
            if selected:
                cv2.rectangle(canvas, (14, top+2), (w-15, bottom-2), COL_ACCENT, 1)
            if action == "PINCH_MODE":
                caption = "Pinch mode: switch to " + ("single / drag" if controller.click_count == 2 else "double-click")
            if action == "CLOSE" and menu.confirm_until is not None:
                caption = "CONFIRM CLOSE - pinch again"
            label(caption, 30, (top+bottom)//2+5, .50, color, 1)
        if pose is not None:
            y_tip = max(55, min(55+h-1, 55+round(pose.index[1]*h)))
            cv2.circle(canvas, (w-30, y_tip), 7, COL_ACCENT, -1)
        target = menu.target.title if menu.target else "None - focus an app before opening menu"
        target = target.encode("ascii","replace").decode("ascii")
        label("Target: "+target[:62], 12, 55+h+46, .44, COL_MUTED)
        label("Fist to cancel | Close requires two pinches", 12, 55+h+67, .44, COL_MUTED)
    return canvas

def main():
    parser = argparse.ArgumentParser(description="GestureOS desktop controller")
    parser.add_argument("--dry-run", action="store_true", help="Preview gestures without sending desktop commands")
    args = parser.parse_args()
    if os.name != "nt" and not args.dry_run:
        print("GestureOS 4.0 is designed for Windows. Run tests on any OS.")
        return 1
    try:
        import cv2
        import numpy as np
        from hand_detector import HandDetector
        from gesture_controller import GestureController
    except ImportError as exc:
        print(f"Missing dependency: {exc}\nRun Setup.bat, then Start_GestureOS.bat.")
        return 1

    failsafe_errors = ()
    if args.dry_run:
        from simulated_control import SimulatedControl
        backend = SimulatedControl()
        print("Dry run: desktop actions are simulated.")
    else:
        import pyautogui
        from windows_control import WindowsControl
        failsafe_errors = (pyautogui.FailSafeException,)
        backend = WindowsControl()

    cap = None
    detector = None
    controller = None
    try:
        cap = cv2.VideoCapture(config.CAMERA_INDEX, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(config.CAMERA_INDEX)
        if not cap.isOpened():
            raise RuntimeError("Camera unavailable. Close other camera apps or change CAMERA_INDEX in config.py.")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS, config.CAMERA_FPS)
        detector = HandDetector()
        controller = GestureController(backend)
        keys = GlobalKeys()
        guide = True
        fps = 0.0
        last = time.monotonic()
        print("GestureOS ready. Ctrl+Alt+P = pause; Ctrl+Alt+Q = quit; Ctrl+Alt+M = menu.")
        print("Move the physical mouse to a screen corner for the PyAutoGUI failsafe.")
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW, config.CAMERA_WIDTH+330, 685)
        menu_topmost = False
        while True:
            pressed = keys.poll()
            if "quit" in pressed:
                break
            if "pause" in pressed:
                controller.pause(not controller.paused)
            if "menu" in pressed and not controller.paused:
                if controller.menu.active:
                    controller.reset()
                else:
                    controller.reset()
                    controller.menu.open(time.monotonic())
            ok, frame = cap.read()
            if not ok:
                controller.reset()
                print("Camera feed lost. Controls stopped.")
                break
            frame = cv2.flip(frame, 1)
            frame, pose = detector.process_frame(frame)
            now = time.monotonic()
            instant = 1/max(.001, now-last)
            fps = instant if fps == 0 else fps*.9+instant*.1
            last = now
            try:
                mode = controller.update(pose, now)
            except failsafe_errors:
                controller.pause(True)
                mode = "PAUSED"
                print("Corner failsafe: controls paused. Move the mouse away and resume.")
            desired = bool(controller.menu.active and not args.dry_run)
            if desired != menu_topmost:
                menu_topmost = desired
                try:
                    cv2.setWindowProperty(WINDOW, cv2.WND_PROP_TOPMOST, float(desired))
                except cv2.error:
                    print("Topmost preview unavailable. Keep the preview visible.")
            canvas = render(cv2, np, frame, pose, controller, mode, fps, guide)
            if args.dry_run:
                cv2.putText(canvas, "SIMULATION", (16, 48), cv2.FONT_HERSHEY_SIMPLEX, .4, COL_ACCENT, 1)
            cv2.imshow(WINDOW, canvas)
            key = cv2.waitKey(1) & 0xff
            if key in (ord("q"), 27):
                break
            if key == ord("p"):
                controller.pause(not controller.paused)
            if key == ord("g"):
                guide = not guide
            if key == ord("r"):
                controller.reset()
            if key == ord("d"):
                controller.click_count = 3 - controller.click_count
                controller.reset()
            try:
                if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
            except cv2.error:
                break
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print(f"GestureOS stopped: {exc}")
        return 1
    finally:
        if controller:
            controller.pause(True)
        if detector:
            detector.close()
        if cap:
            cap.release()
        cv2.destroyAllWindows()
        print("GestureOS stopped. No gesture actions remain active.")

if __name__ == "__main__":
    raise SystemExit(main())

"""Allowlisted Windows application and window management operations."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
from action_menu import WindowTarget, TARGET_ACTIONS


class WindowActions:
    def __init__(self, keyboard):
        self.keyboard = keyboard
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        u = self.user32
        signatures = {
            "GetForegroundWindow": ([], wintypes.HWND),
            "GetShellWindow": ([], wintypes.HWND),
            "IsWindow": ([wintypes.HWND], wintypes.BOOL),
            "IsWindowVisible": ([wintypes.HWND], wintypes.BOOL),
            "IsZoomed": ([wintypes.HWND], wintypes.BOOL),
            "GetWindowThreadProcessId": ([wintypes.HWND, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD),
            "GetWindowTextW": ([wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
            "GetClassNameW": ([wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
            "ShowWindowAsync": ([wintypes.HWND, ctypes.c_int], wintypes.BOOL),
            "PostMessageW": ([wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM], wintypes.BOOL),
        }
        for name, (argtypes, restype) in signatures.items():
            fn = getattr(u, name)
            fn.argtypes = argtypes
            fn.restype = restype

    def _pid(self, hwnd):
        if not hwnd:
            return 0
        value = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(value))
        return value.value

    def _title(self, hwnd):
        buf = ctypes.create_unicode_buffer(512)
        self.user32.GetWindowTextW(hwnd, buf, len(buf))
        return buf.value

    def _ordinary(self, hwnd):
        u = self.user32
        if (not hwnd or not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd)
                or hwnd == u.GetShellWindow() or self._pid(hwnd) in (0, os.getpid())):
            return False
        buf = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, buf, len(buf))
        if buf.value in {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}:
            return False
        return bool(self._title(hwnd))

    def get_target_window(self):
        hwnd = self.user32.GetForegroundWindow()
        if not self._ordinary(hwnd):
            return None
        return WindowTarget(int(hwnd), self._pid(hwnd), self._title(hwnd))

    def _target_valid(self, target, exact_title=False):
        if target is None or not self._ordinary(target.handle):
            return False
        if self._pid(target.handle) != target.pid:
            return False
        if exact_title and self._title(target.handle) != target.title:
            return False
        # The preview may become foreground when shown above other windows.
        # Otherwise a focus change invalidates the captured target.
        foreground = self.user32.GetForegroundWindow()
        return foreground == target.handle or self._pid(foreground) == os.getpid()

    def perform_action(self, action, target):
        # Check corner failsafe before any action, including native API calls.
        self.keyboard.failSafeCheck()
        try:
            root = Path(os.environ.get("WINDIR", r"C:\Windows"))
            programs = {
                "NOTEPAD": root / "System32" / "notepad.exe",
                "CALCULATOR": root / "System32" / "calc.exe",
                "EXPLORER": root / "explorer.exe",
            }
            if action in programs:
                subprocess.Popen([str(programs[action])], shell=False)
                return True, "App launch requested"
            if action == "START":
                self.keyboard.press("win")
                return True, "Start menu requested"
            if action == "SWITCH":
                self.keyboard.hotkey("alt", "tab")
                return True, "Window switch requested"
            if action in TARGET_ACTIONS:
                if not self._target_valid(target, exact_title=(action == "CLOSE")):
                    return False, "Target changed - focus an app and reopen menu"
                hwnd = target.handle
                u = self.user32
                if action == "MINIMIZE":
                    ok = u.ShowWindowAsync(hwnd, 6)  # SW_MINIMIZE
                    return bool(ok), "Minimize requested" if ok else "Minimize unavailable"
                if action == "MAXIMIZE":
                    command = 9 if u.IsZoomed(hwnd) else 3  # SW_RESTORE / SW_MAXIMIZE
                    ok = u.ShowWindowAsync(hwnd, command)
                    return bool(ok), "Window size change requested" if ok else "Window size unavailable"
                if action == "CLOSE":
                    # Graceful WM_CLOSE lets the target application prompt to save.
                    # No process termination, shutdown or lock-screen action.
                    ok = u.PostMessageW(hwnd, 0x0010, 0, 0)
                    return bool(ok), "Close requested - check for save prompt" if ok else "Close unavailable"
            return False, "Unsupported action"
        except OSError as exc:
            print(f"Window action failed: {exc}")
            return False, "Action unavailable"

# GestureOS 4.0

A Windows desktop controller using a webcam, MediaPipe hand landmarks, Python and PyAutoGUI. Camera processing stays local. This is a touchless desktop utility for the primary monitor.

## What changed in 4.0

- Dedicated double-click gesture to open desktop shortcuts.
- A hands-free action menu for opening apps, opening Start, switching windows, minimizing, maximizing/restoring, and closing an active window.
- Toggle single-click/drag and double-click pinch modes from the action menu.
- Close requires two separate confirmed pinches. The application checks the original target window before sending a normal Windows close request.
- Existing adaptive cursor smoothing, scrolling, right-click, volume and brightness controls are retained.
- The action menu has visible hover selection and target-window feedback.
- 46 hardware-independent unit tests cover state logic, gesture transitions, target safeguards and mocked Windows operations. GitHub Actions runs them on pushes and pull requests.

## Windows setup

Use 64-bit Python 3.11. Extract the ZIP into a new folder, then open the folder containing `main.py` in VS Code. Run `Setup.bat`, then `Start_GestureOS.bat`.

Or run these commands in PowerShell inside the extracted project folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --dry-run
```

Dry run processes live camera frames but simulates desktop actions. Once you have checked tracking and menu selection, remove `--dry-run` to enable real desktop control.

Dependencies retain the MediaPipe 0.10.18 release used by the previous working version.

## Gesture controls

Use one hand and keep the whole hand visible to the webcam with good lighting. Finger counts below exclude the thumb.

| Gesture | Command |
| --- | --- |
| Index extended | Move pointer |
| Thumb-index pinch and release | Left click (default) |
| Hold thumb-index pinch, move, release | Drag and drop in single-click mode |
| Point first, then extend index and pinky (other fingers folded), hold briefly | Double click at the current pointer |
| Index + ring extended | Right click once per pose |
| Index + middle extended | Move hand up/down to scroll |
| Index + middle + ring extended | Move hand up/down for volume |
| Four fingers extended | Move hand up/down for brightness |
| Thumbs up (other four fingers folded) for about 0.65 seconds | Open action menu |
| Fist or hand out of view | Stop controls; no shutdown or desktop shortcut |

### Opening an application

**Option A: desktop icons.** Point at the shortcut with your index finger, then extend your index and pinky without moving the cursor. Hold about 0.4 seconds. This sends a Windows double-click once. Return to the pointing pose before repeating.

**Option B: pinch once to open.** Hold thumbs up to open the menu. With your index extended, hover over the `Pinch mode: switch to double-click` row. Pinch and release to select it. The menu closes and future pinches send two clicks. Repeat the menu toggle to return to single-click and drag mode.

**Option C: direct access.** Hold thumbs up, point at Notepad, Calculator, File Explorer, or Start in the menu, and pinch to confirm.

## Window menu

The preview attempts to come to the front only while the action menu is open. Keep it visible if topmost positioning is unsupported.

1. To control an existing window, first focus it with the usual cursor and click gestures. The window must be open and foreground.
2. Hold thumbs up to open the menu. Keep the hand visible while changing to the index-finger pose.
3. Move the index finger vertically to highlight a row in the camera image. No physical mouse action occurs in the menu. Hold the selection briefly until highlighted as ready, then pinch.
4. For Close, release the first pinch and select the same Close row with a second deliberate pinch within six seconds. Confirm the displayed target name before acting. Windows may show a normal save prompt.
5. Hold a closed fist to cancel. Losing tracking cancels immediately. The menu also times out after 25 seconds.

| Menu action | Effect |
| --- | --- |
| Open Start menu | Opens Windows Start; use gestures to select another app |
| Open Notepad | Starts Notepad |
| Open Calculator | Starts Calculator |
| Open File Explorer | Opens File Explorer |
| Switch app | Sends Alt+Tab |
| Pinch mode | Toggles single-click/drag and double-click |
| Minimize active window | Minimizes the captured foreground app |
| Maximize / restore window | Toggles the size of the captured app window |
| Close active window | Requests normal close of the captured app after two confirmations |

The preview itself, the desktop, and the taskbar cannot be chosen as the target window. If focus changes to another app, or the close target's title changes, window commands can be rejected; focus the intended window and reopen the menu. The close command sends WM_CLOSE, so the target application can offer to save changes. No force-kill, shutdown or screen-lock commands.

## Backup keyboard controls

| Key | Action |
| --- | --- |
| Ctrl+Alt+P | Pause/resume even when another app has focus |
| Ctrl+Alt+Q | Quit |
| Ctrl+Alt+M | Open/cancel menu while your hand is visible |
| P | Pause/resume with preview focused |
| D | Toggle pinch mode with preview focused |
| G | Toggle gesture guide |
| R | Reset gesture state |
| Q / Esc | Quit from preview |

Moving the physical mouse to a screen corner triggers PyAutoGUI's failsafe on the next mouse/window action. The app pauses and releases a held mouse button. Move the physical mouse away and resume if desired. Ctrl+C in the terminal exits. Brightness adjustments stay at or above 15%.

## Architecture

| Module | Responsibility |
| --- | --- |
| `main.py` | Camera lifecycle, preview, action-menu rendering, backup keyboard controls |
| `hand_detector.py` | MediaPipe landmark extraction |
| `hand_pose.py` | Landmark geometry and pose classification |
| `gesture_controller.py` | Gesture state machine, pointer, drag, scroll and multimedia controls |
| `action_menu.py` | Dwell selection, menu state and close confirmation |
| `cursor_smoothing.py` | One Euro filtering and screen mapping |
| `window_actions.py` | Allowlisted Windows app launches and guarded window operations |
| `windows_control.py` | Real desktop, audio and brightness adapters |
| `simulated_control.py` | Safe simulation backend |
| `config.py` | Camera, smoothing, pose and menu timing |
| `tests/` | Platform-independent tests with mocked desktop calls |

## Tests and manual verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests run with the standard library and do not need a camera or Windows. Passing tests do not establish physical gesture recognition accuracy or Windows hardware compatibility.

- [ ] Start in dry-run mode and try the thumb-up menu.
- [ ] Hover and pinch a menu row; check that selection follows the visible row.
- [ ] Confirm that a fist cancels the menu and lost hand tracking issues no commands.
- [ ] Enable real controls. Point at a harmless desktop shortcut and double-click using index + pinky.
- [ ] Toggle double-click pinch mode from the menu and verify a single pinch produces a double-click.
- [ ] Launch Notepad from the menu and test minimize/maximize/restore.
- [ ] Use an empty Notepad window to test the two-pinch close sequence.
- [ ] Test close cancellation, pausing and the physical mouse failsafe.
- [ ] Verify cursor, drag, scroll, volume and brightness functions on the target laptop.

## Tuning and limitations

Adjust timing and thresholds in `config.py`. If the thumbs-up pose is difficult to detect, keep your thumb extended vertically and the other fingers folded, or use the backup menu shortcut. The menu uses a stable pointing hold to prevent accidental selection. Increasing hold times can improve reliability at the expense of responsiveness.

Windows app launching and window management depend on app availability, normal Windows permissions, focus and window state. Audio and brightness depend on supported hardware. The program supports one hand and the primary display. Camera lighting, hand orientation and tracking quality affect behavior. Code and simulated tests are verified; webcam and live Windows actions require testing on your machine.

## GitHub upgrade

If upgrading an existing repository, copy the new source files into its existing root while retaining the .git directory and history. Do not include the virtual environment or private files.

```powershell
git status
git add .
git status
git commit -m "Add hands-free app launcher and window management"
git push
```

Avoid force-pushing. Update the README screenshots and demo after testing on your laptop.

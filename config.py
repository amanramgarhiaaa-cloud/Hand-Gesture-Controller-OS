"""GestureOS settings. Adjust these after trying the camera on your laptop."""
CAMERA_INDEX = 0
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
CAMERA_FPS = 30
DETECTION_CONFIDENCE = 0.75
TRACKING_CONFIDENCE = 0.75

# Fractions of camera frame; use a comfortably reachable box.
CURSOR_MARGIN_X = 0.13
CURSOR_MARGIN_Y = 0.13
CURSOR_SCREEN_INSET = 3  # preserves PyAutoGUI's physical corner failsafe
CURSOR_DEAD_ZONE = 3.0  # screen pixels
FILTER_MIN_CUTOFF = 1.6
FILTER_BETA = 0.012
FILTER_D_CUTOFF = 1.0
MODE_HOLD = 0.30
POINTER_HOLD = 0.12
PINCH_CLOSE = 0.27  # thumb-index distance / average palm scale
PINCH_OPEN = 0.40
PINCH_HOLD = 0.055
PINCH_RELEASE_HOLD = 0.055
PINCH_INDEX_REACH = 1.05  # fingertip distance from wrist / PIP distance
SCROLL_STEP = 0.022  # frame-height fraction per notch
SCROLL_MAX_PER_FRAME = 3
LEVEL_TRAVEL = 0.36  # fraction of frame height spanning 100%
LEVEL_DEAD_ZONE = 0.025
LEVEL_UPDATE_INTERVAL = 0.25
LEVEL_STEP = 2
MIN_BRIGHTNESS = 15
BRIGHTNESS_DISPLAY = 0

# Window commands have deliberate hold and confirmation periods.
DOUBLE_CLICK_HOLD = 0.40
MENU_HOLD = 0.65
MENU_Y_MIN = 0.04
MENU_Y_MAX = 0.96
MENU_SELECT_HOLD = 0.22
MENU_PINCH_HOLD = 0.18
MENU_CANCEL_HOLD = 0.45
MENU_TIMEOUT = 25.0
MENU_CLOSE_CONFIRM_TIMEOUT = 6.0

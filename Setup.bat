@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv
    if errorlevel 1 (
        echo Python 3.11 not found. Install 64-bit Python 3.11 with the Windows launcher.
        pause
        exit /b 1
    )
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "import mediapipe as mp; assert hasattr(mp, 'solutions'); import cv2; print('Camera dependencies ready')"
if errorlevel 1 goto failed
echo Setup complete. Run Start_GestureOS.bat.
pause
exit /b 0
:failed
echo Setup failed. Check the errors above.
pause
exit /b 1

@echo off
echo ========================================
echo  OpenOSC Theme Maker v1.0 - Windows Build
echo ========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not in PATH. Install Python 3.8+ from python.org
    pause
    exit /b 1
)

echo Installing dependencies...
pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo ERROR: pip install failed
    pause
    exit /b 1
)

echo.
echo Building single-file executable...
pyinstaller --noconfirm --onefile --windowed --name "OpenOSC Theme Maker" theme_maker.py

if exist "dist\OpenOSC Theme Maker.exe" (
    echo.
    echo SUCCESS: dist\OpenOSC Theme Maker.exe
    echo You can copy this file to any Windows 7 / 10 / 11 PC.
) else (
    echo.
    echo Build may have failed – check the output above.
)

echo.
pause

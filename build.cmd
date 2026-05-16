@echo off
pip install pyinstaller >nul 2>&1
python -m PyInstaller --onefile --noconsole --name map-sync --hidden-import pystray._win32 --icon icon.ico main.py
if errorlevel 1 (
    echo Build misslyckades.
    pause
    exit /b 1
)
copy /y config.json dist\config.json >nul
echo.
echo dist\map-sync.exe och dist\config.json ar klara.

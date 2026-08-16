@echo off
rem MysSign launcher - double click to run the GUI (source edition)
rem Requires Python 3.11+ and:  pip install requests PySide6 qrcode
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
where pythonw >nul 2>nul
if errorlevel 1 (
    echo [ERROR] pythonw.exe not found. Please install Python 3.11+ and check "Add to PATH".
    echo Or double click the packaged version: dist\MysSign\MysSign.exe
    pause
    exit /b 1
)
start "" pythonw -m myssign

@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python start.py --usb
) else (
    py -3 start.py --usb
)
if errorlevel 1 pause

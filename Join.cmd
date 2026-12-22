@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python join.py
) else (
 py -3 join.py
)
pause

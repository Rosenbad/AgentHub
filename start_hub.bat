@echo off
cd /d "%~dp0"
chcp 65001 >nul 2>&1
title AgentHub Launcher
echo ===================================
echo       AgentHub Launcher
echo ===================================
echo.
echo Backend: http://127.0.0.1:8088
echo Frontend: http://localhost:3000
echo Close this window to stop all services
echo.

REM Try to find Python
where python >nul 2>&1
if %errorlevel% equ 0 (
    python launcher.py
) else (
    echo ERROR: Python not found in PATH
    echo Please install Python or add it to PATH
    pause
    exit /b 1
)

echo.
echo AgentHub stopped
pause

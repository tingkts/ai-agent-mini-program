@echo off
rem Windows launcher. Double-click for interactive mode, or pass arguments: list / find ... / delete ...
setlocal
chcp 65001 >nul
set "SCRIPT=%~dp0delete_claude_session.py"
set "RC=9009"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -X utf8 -I "%SCRIPT%" %*
    goto :done
)
where python >nul 2>nul
if not errorlevel 1 (
    python -X utf8 -I "%SCRIPT%" %*
    goto :done
)
echo Python 3.8+ not found. Install it from https://www.python.org/downloads/
goto :end
:done
set "RC=%ERRORLEVEL%"
:end
rem Keep the window open when started by double-click (no arguments)
if "%~1"=="" pause
exit /b %RC%

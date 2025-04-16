@echo off
rem Double-click to open the log viewer (mark records as confirmed).
start "" powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0Review-Logs.ps1"

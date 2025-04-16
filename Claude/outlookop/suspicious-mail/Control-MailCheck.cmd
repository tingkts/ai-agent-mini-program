@echo off
rem Double-click to open the control menu. Or pass: Start / Stop / Status / RunNow
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Control-MailCheck.ps1" %*
if "%~1"=="" pause

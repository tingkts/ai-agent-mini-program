@echo off
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*claude_usage_overlay.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

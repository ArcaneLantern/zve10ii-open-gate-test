@echo off
set "VERSION=0.2"
title ZV-E10 II xml3x2 putback - kit %VERSION%
rem ZV-E10 II (firmware 1.02): xml3x2_zve10m2_v1. OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
cd /d "%~dp0"
echo ==== ZV-E10 II xml3x2 putback, kit %VERSION%: zve10m2_apply.py xml3x2-putback; X20 e57674f4 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" xml3x2-putback %*
echo.
echo (ZV-E10 II xml3x2 putback, kit %VERSION%, finished)
pause

@echo off
set "VERSION=0.2"
title ZV-E10 II Bright Monitoring Focus Magnifier putback - kit %VERSION%
rem ZV-E10 II (firmware 1.02): put back Focus Magnifier during Bright Monitoring (G38, brightmag_zve10m2_v1).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
cd /d "%~dp0"
echo ==== ZV-E10 II Bright Monitoring Focus Magnifier putback, kit %VERSION%: zve10m2_apply.py brightmag-putback; G38 4d1b9eb5 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" brightmag-putback %*
echo.
echo (ZV-E10 II Bright Monitoring Focus Magnifier putback, kit %VERSION%, finished)
pause

@echo off
set "VERSION=0.2"
title ZV-E10 II Bright Monitoring Focus Magnifier - kit %VERSION%
rem ZV-E10 II (firmware 1.02): unlock Focus Magnifier during Bright Monitoring (G37, brightmag_zve10m2_v1).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
cd /d "%~dp0"
echo ==== ZV-E10 II Bright Monitoring Focus Magnifier, kit %VERSION%: zve10m2_apply.py brightmag; G37 a545c98a ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" brightmag %*
echo.
echo (ZV-E10 II Bright Monitoring Focus Magnifier, kit %VERSION%, finished)
pause

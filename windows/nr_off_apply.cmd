@echo off
set "VERSION=0.2"
title ZV-E10 II NR Off (temporal + spatial) - kit %VERSION%
rem ZV-E10 II (firmware 1.02): disable temporal 3DNR (V16) and spatial NR (Y16) in cpapp-b.bin (< 0xbc4000).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
cd /d "%~dp0"
echo ==== ZV-E10 II NR Off, kit %VERSION%: zve10m2_apply.py nr-off (V16, Y16) ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" nr-off %*
echo.
echo (ZV-E10 II NR Off, kit %VERSION%, finished)
pause

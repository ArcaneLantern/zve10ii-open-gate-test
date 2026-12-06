@echo off
set "VERSION=0.2"
title ZV-E10 II NR Off All put back - kit %VERSION%
rem ZV-E10 II (firmware 1.02): put back temporal 3DNR, spatial NR and LIM28 limiter (Z17, V17) in cpapp-b.bin.
cd /d "%~dp0"
echo ==== ZV-E10 II NR Off All put back, kit %VERSION%: zve10m2_apply.py nr-putback --nr-off --lim28-off (Z17, V17) ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" nr-putback --nr-off --lim28-off %*
echo.
echo (ZV-E10 II NR Off All put back, kit %VERSION%, finished)
pause

@echo off
set "VERSION=0.2"
title ZV-E10 II cardspeed400 apply - kit %VERSION%
rem ZV-E10 II (firmware 1.02): cardspeed400_zve10m2_v1. OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
cd /d "%~dp0"
echo ==== ZV-E10 II cardspeed400 apply, kit %VERSION%: zve10m2_apply.py cardspeed400; c36 dbac9360 c37 b00f28be ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" cardspeed400 %*
echo.
echo (ZV-E10 II cardspeed400 apply, kit %VERSION%, finished)
pause

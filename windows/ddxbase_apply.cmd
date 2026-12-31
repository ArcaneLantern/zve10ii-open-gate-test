@echo off
set "VERSION=0.2"
title ZV-E10 II ddxbase apply - kit %VERSION%
rem ZV-E10 II (firmware 1.02): ddxbase_zve10m2_v1. OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
cd /d "%~dp0"
echo ==== ZV-E10 II ddxbase apply, kit %VERSION%: zve10m2_apply.py ddxbase; D16 2bbbb6c6 E16 e6356eb2 Y16 0fce6b6a Z16 ebb3d2d5 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" ddxbase %*
echo.
echo (ZV-E10 II ddxbase apply, kit %VERSION%, finished)
pause

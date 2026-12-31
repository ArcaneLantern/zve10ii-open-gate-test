@echo off
set "VERSION=0.2"
title ZV-E10 II ddxbase putback - kit %VERSION%
rem ZV-E10 II (firmware 1.02): put back ddxbase_zve10m2_v1. OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
cd /d "%~dp0"
echo ==== ZV-E10 II ddxbase putback, kit %VERSION%: zve10m2_apply.py ddxbase-putback; Z17 7f07b148 Y17 53698c38 E17 238ce9b9 D17 7dda20cf ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" ddxbase-putback %*
echo.
echo (ZV-E10 II ddxbase putback, kit %VERSION%, finished)
pause

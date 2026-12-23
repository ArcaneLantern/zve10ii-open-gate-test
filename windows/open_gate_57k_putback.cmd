@echo off
set "VERSION=0.4"
title ZV-E10 II open gate 57k putback - kit %VERSION%
rem ZV-E10 II (firmware 1.02): put the 5.76K state back to stock: S17, K20, K17, L6, L14, UC16.
rem UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
rem Its last step (UC16) looks at one setting that the camera SAVES, which the 5.76K step of kits before 0.4 left at 3, and puts it back to 0 (README, The saved 5.7K setting).
cd /d "%~dp0"
echo ==== ZV-E10 II open gate 57k putback, kit %VERSION%: zve10m2_apply.py putback57 (395c5ed65b47); S17 45c76d58 K20 0d365c13 K17 a76ddde4 L6 e73b6c4c L14 ddc7e1f9 UC16 6c8ed0a9 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" putback57 %*
echo.
echo (ZV-E10 II open gate 57k putback, kit %VERSION%, finished)
pause

@echo off
set "VERSION=0.2"
title ZV-E10 II open gate screen apply - kit %VERSION%
rem ZV-E10 II (firmware 1.02): only the screen step S16 (the 3:2 rear screen filled, the focus frames moved), on top of an applied open gate. Sent only if the read-only check reads rear panel type 3.
rem UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
cd /d "%~dp0"
echo ==== ZV-E10 II open gate screen apply, kit %VERSION%: zve10m2_apply.py screen (73bd464e558c); check c9b06323 S16 36c1791d ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" screen %*
echo.
echo (ZV-E10 II open gate screen apply, kit %VERSION%, finished)
pause

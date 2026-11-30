@echo off
set "VERSION=0.2"
title ZV-E10 II open gate apply no screen - kit %VERSION%
rem ZV-E10 II (firmware 1.02): the open gate without the screen step: L13, L5, L16, L19 (use this if the check says the rear panel is not type 3).
rem UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
cd /d "%~dp0"
echo ==== ZV-E10 II open gate apply no screen, kit %VERSION%: zve10m2_apply.py apply --no-screen (73bd464e558c); check c9b06323 L13 fe15ab1e L5 655a1377 L16 95422e7c L19 4fc317ba ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" apply --no-screen %*
echo.
echo (ZV-E10 II open gate apply no screen, kit %VERSION%, finished)
pause

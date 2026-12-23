@echo off
set "VERSION=0.4"
title ZV-E10 II open gate 57k apply dsq menu - kit %VERSION%
rem ZV-E10 II (firmware 1.02): the 5.76K state with the De-Squeeze Display menu (U37 after S16).
rem UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
cd /d "%~dp0"
echo ==== ZV-E10 II open gate 57k apply dsq menu, kit %VERSION%: zve10m2_apply.py apply57 --dsq-menu (395c5ed65b47); check f4bfd5a2 L13 fe15ab1e L5 655a1377 K16 cedc1b12 K19 6c1ea5ff S16 36c1791d U37 44467603 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" apply57 --dsq-menu %*
echo.
echo (ZV-E10 II open gate 57k apply dsq menu, kit %VERSION%, finished)
pause

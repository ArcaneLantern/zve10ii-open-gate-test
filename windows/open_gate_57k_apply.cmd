@echo off
set "VERSION=0.2"
title ZV-E10 II open gate 57k apply - kit %VERSION%
rem ZV-E10 II (firmware 1.02): the 5.76K state (cold boot, Still mode): L13, L5, K16, K19, S16. 5760x3840 files at 24p (25p on PAL), 300 Mbps, no B frames, MP4 headers at 5760x3840. Cannot be mixed with open_gate_apply; 5.76K clips are not set up to play in the camera.
rem UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
cd /d "%~dp0"
echo ==== ZV-E10 II open gate 57k apply, kit %VERSION%: zve10m2_apply.py apply57 (73bd464e558c); check c9b06323 L13 fe15ab1e L5 655a1377 K16 b553099c K19 6c1ea5ff S16 36c1791d ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" apply57 %*
echo.
echo (ZV-E10 II open gate 57k apply, kit %VERSION%, finished)
pause

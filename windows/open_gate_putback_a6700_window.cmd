@echo off
set "VERSION=0.2"
title ZV-E10 II open gate putback a6700 window - kit %VERSION%
rem ZV-E10 II (firmware 1.02): put back the state open_gate_apply_a6700_window applied (W6 for L6).
rem UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
cd /d "%~dp0"
echo ==== ZV-E10 II open gate putback a6700 window, kit %VERSION%: zve10m2_apply.py putback --a6700-window (73bd464e558c); S17 45c76d58 L20 fe8a6b70 L17 3b662320 W6 7d02e3ac L14 ddc7e1f9 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" putback --a6700-window %*
echo.
echo (ZV-E10 II open gate putback a6700 window, kit %VERSION%, finished)
pause

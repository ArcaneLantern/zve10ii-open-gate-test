@echo off
set "VERSION=0.2"
title ZV-E10 II open gate 57k putback dsq menu - kit %VERSION%
rem ZV-E10 II (firmware 1.02): put back open_gate_57k_apply_dsq_menu: U38 first (choose 3:2 in the menu before), then S17, K20, K17, L6, L14.
rem UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
cd /d "%~dp0"
echo ==== ZV-E10 II open gate 57k putback dsq menu, kit %VERSION%: zve10m2_apply.py putback57 --dsq-menu (73bd464e558c); U38 9d2f9924 S17 45c76d58 K20 0d365c13 K17 afc40ab8 L6 e73b6c4c L14 ddc7e1f9 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" putback57 --dsq-menu %*
echo.
echo (ZV-E10 II open gate 57k putback dsq menu, kit %VERSION%, finished)
pause

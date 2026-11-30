@echo off
set "VERSION=0.2"
title ZV-E10 II open gate check readonly - kit %VERSION%
rem ZV-E10 II (firmware 1.02): read-only check of the open-gate sites and the panel types. Verdict READY / NOT READY.
rem READ-ONLY: nothing in the camera's memory or settings is changed. Extra options are passed on, e.g.  --dry-run  --selftest
cd /d "%~dp0"
echo ==== ZV-E10 II open gate check readonly, kit %VERSION%: zve10m2_run.py check; check c9b06323 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
set /p FWV=Firmware version shown in the camera's menu (Setup, Version), e.g. 1.02:
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_run.py" check --go --firmware-shown %FWV% %*
echo.
echo The results are in windows\camera_private (newest folder). Zip that folder and send it back.
echo (ZV-E10 II open gate check readonly, kit %VERSION%, finished)
pause

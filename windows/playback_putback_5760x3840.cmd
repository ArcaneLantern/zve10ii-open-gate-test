@echo off
rem ZV-E10 II (firmware 1.02): put back 5.7K in-camera playback (PL30 -> PL20).
rem OFFLINE-EMULATED ONLY -- not yet tested on physical ZV-E10 II hardware.
rem Cold boot (battery out for 10 seconds) to restore K19 to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" playback57-putback %*
echo.
pause

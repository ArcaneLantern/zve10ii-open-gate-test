@echo off
rem SPDX-License-Identifier: GPL-3.0-only
rem Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
rem For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
rem never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
set "VERSION=0.5"
title ZV-E10 II open gate test2 output size - kit %VERSION%
rem ZV-E10 II (firmware 1.02): DIAGNOSTIC 2, NOT A STATE TO SHOOT WITH AND NOT MEANT TO RECORD: diagnostic 1 plus the output size 3840x2560 (L13 + L5 + L16), WITHOUT the encoder step, then one read-only session. Expected, and the correct result: a steady picture, and a recording that STOPS BY ITSELF AFTER ABOUT A SECOND (the encoder is still set for 2,160 rows).
rem Works on some ZV-E10 IIs only (README, What testers found). WRITES into the camera's memory (not firmware, not settings). A cold boot (USB unplugged, battery out for 10 seconds) returns it to stock; so does a restart of the camera. The power switch alone can leave a mixed state (issue 6): keep the camera switched on.
cd /d "%~dp0"
echo ==== ZV-E10 II open gate test2 output size, kit %VERSION%: zve10m2_apply.py test2 --movie-check (4068577835d8); check f4bfd5a2 L13 fe15ab1e L5 655a1377 L16 95422e7c ====
echo ZV-E10 II open gate test kit %VERSION% (build c7a52395f42e8df4b6828048bb517565) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" test2 --movie-check %*
echo.
echo (ZV-E10 II open gate test2 output size, kit %VERSION%, finished)
pause

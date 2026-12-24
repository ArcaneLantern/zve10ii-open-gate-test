@echo off
rem SPDX-License-Identifier: GPL-3.0-only
rem Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
rem For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
rem never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
set "VERSION=0.5"
title ZV-E10 II open gate 57k putback dsq menu - kit %VERSION%
rem ZV-E10 II (firmware 1.02): put back open_gate_57k_apply_dsq_menu: U38 first (choose 3:2 in the menu before), then S17, K20, K17, L6, L14, UC16.
rem Works on some ZV-E10 IIs only (README, What testers found). WRITES into the camera's memory (not firmware); the last step also clears the saved 5.7K setting. A cold boot (USB unplugged, battery out for 10 seconds) returns it to stock; so does a restart of the camera. The power switch alone can leave a mixed state (issue 6): keep the camera switched on.
rem Its last step (UC16) looks at one setting that the camera SAVES, which the 5.76K step of kits before 0.4 left at 3, and puts it back to 0 (README, The saved 5.7K setting).
cd /d "%~dp0"
echo ==== ZV-E10 II open gate 57k putback dsq menu, kit %VERSION%: zve10m2_apply.py putback57 --dsq-menu (4068577835d8); U38 9d2f9924 S17 45c76d58 K20 0d365c13 K17 a76ddde4 L6 e73b6c4c L14 ddc7e1f9 UC16 6c8ed0a9 ====
echo ZV-E10 II open gate test kit %VERSION% (build c7a52395f42e8df4b6828048bb517565) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" putback57 --dsq-menu %*
echo.
echo (ZV-E10 II open gate 57k putback dsq menu, kit %VERSION%, finished)
pause

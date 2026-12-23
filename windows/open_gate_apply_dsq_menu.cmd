@echo off
rem SPDX-License-Identifier: GPL-3.0-only
rem Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
rem For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
rem never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
set "VERSION=0.4"
title ZV-E10 II open gate apply dsq menu - kit %VERSION%
rem ZV-E10 II (firmware 1.02): the open gate WITH THE DE-SQUEEZE DISPLAY MENU (kit 0.2): open_gate_apply, then U37: MENU, the page of Brightness Setup, De-Squeeze Display with 3:2, 2:1, 2.25:1, 2.39:1, 2.55:1, 1.33V, 1.5V, 1.6V, 1.7V for movie and stills. A new menu item for this body; built and emulated, not run on a ZV-E10 II.
rem UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
cd /d "%~dp0"
echo ==== ZV-E10 II open gate apply dsq menu, kit %VERSION%: zve10m2_apply.py apply --dsq-menu (394fde009388); check f4bfd5a2 L13 fe15ab1e L5 655a1377 L16 95422e7c L19 4fc317ba S16 36c1791d U37 44467603 ====
echo ZV-E10 II open gate test kit %VERSION% (build c7a52395f42e8df4b6828048bb517565) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zve10m2_apply.py" apply --dsq-menu %*
echo.
echo (ZV-E10 II open gate apply dsq menu, kit %VERSION%, finished)
pause

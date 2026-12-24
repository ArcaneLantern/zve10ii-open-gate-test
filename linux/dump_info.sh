#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 gsaintmartin, jeromykovatana (contributors; see NOTICE)
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
# ZV-E10 II (firmware 1.02): read-only dump of facts for the port (the logs that show a restart, tables, memory map).
# READ-ONLY: nothing in the camera's memory or settings is changed. Extra options are passed on, e.g.  --dry-run  --selftest
VERSION="0.5"
printf '\033]0;%s\007' "ZV-E10 II open gate dump info - kit $VERSION"
echo "==== ZV-E10 II open gate dump info, kit $VERSION: zve10m2_run.py dump; dump 62d28bee ===="
echo "ZV-E10 II open gate test kit $VERSION (build c7a52395f42e8df4b6828048bb517565) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
case " $* " in
  *" --dry-run "*|*" --selftest "*) "$PWD/run.sh" run dump "$@"; rc=$?; echo "(ZV-E10 II open gate dump info, kit $VERSION, finished)"; exit $rc ;;
esac
read -r -p "Firmware version shown in the camera's menu (Setup, Version), e.g. 1.02: " FWV
echo "The results go to windows/camera_private (newest folder). Zip that folder and send it back."
"$PWD/run.sh" run dump --go --firmware-shown "$FWV" "$@"
rc=$?
echo "(ZV-E10 II open gate dump info, kit $VERSION, finished)"
exit $rc

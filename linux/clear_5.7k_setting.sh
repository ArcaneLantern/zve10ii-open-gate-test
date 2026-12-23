#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 gsaintmartin (contributor; see NOTICE)
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
# ZV-E10 II (firmware 1.02): clear the scaler unit-count setting that the 5.76K step of kits before 0.4 left behind (UC16, units0_zve10m2_v1).
# The read-only check first, then one step: it writes 0 only if the byte reads 3; at 0 it says NOTHING TO DO. Emulated; not yet run on a camera.
# The camera SAVES this setting: afterwards switch it off with the POWER SWITCH (not by taking the battery out) and wait 10 seconds.
# The cause was found by jeromykovatana (fx30-open-gate-test issue 31; see NOTICE).
VERSION="0.4"
printf '\033]0;%s\007' "ZV-E10 II clear the saved 5.7K setting - kit $VERSION"
echo "==== ZV-E10 II clear the saved 5.7K setting, kit $VERSION: zve10m2_apply.py clear-57k-setting (394fde009388); check, UC16 6c8ed0a9 ===="
echo "ZV-E10 II open gate test kit $VERSION (build c7a52395f42e8df4b6828048bb517565) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply clear-57k-setting "$@"
rc=$?
echo "(ZV-E10 II clear the saved 5.7K setting, kit $VERSION, finished)"
exit $rc

#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 gsaintmartin (contributor; see NOTICE)
# Part of the ZV-E10 II open gate test kit, https://github.com/ArcaneLantern/zve10ii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
# ZV-E10 II (firmware 1.02): DIAGNOSTIC 2, NOT A STATE TO SHOOT WITH AND NOT MEANT TO RECORD: diagnostic 1 plus the output size 3840x2560 (L13 + L5 + L16), WITHOUT the encoder step, then one read-only session. Expected, and the correct result: a steady picture, and a recording that STOPS BY ITSELF AFTER ABOUT A SECOND (the encoder is still set for 2,160 rows).
# Works on some ZV-E10 IIs only (README, What testers found). WRITES into the camera's memory (not firmware, not settings). A cold boot (USB unplugged, battery out for 10 seconds) returns it to stock; so does a restart of the camera. The power switch alone can leave a mixed state (issue 6): keep the camera switched on.
VERSION="0.5"
printf '\033]0;%s\007' "ZV-E10 II open gate test2 output size - kit $VERSION"
echo "==== ZV-E10 II open gate test2 output size, kit $VERSION: zve10m2_apply.py test2 --movie-check (4068577835d8); check f4bfd5a2 L13 fe15ab1e L5 655a1377 L16 95422e7c ===="
echo "ZV-E10 II open gate test kit $VERSION (build c7a52395f42e8df4b6828048bb517565) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply test2 --movie-check "$@"
rc=$?
echo "(ZV-E10 II open gate test2 output size, kit $VERSION, finished)"
exit $rc

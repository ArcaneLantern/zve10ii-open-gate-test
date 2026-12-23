#!/bin/bash
# ZV-E10 II (firmware 1.02): put back open_gate_57k_apply_dsq_menu: U38 first (choose 3:2 in the menu before), then S17, K20, K17, L6, L14, UC16.
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
# Its last step (UC16) looks at one setting that the camera SAVES, which the 5.76K step of kits before 0.4 left at 3, and puts it back to 0 (README, The saved 5.7K setting).
VERSION="0.4"
printf '\033]0;%s\007' "ZV-E10 II open gate 57k putback dsq menu - kit $VERSION"
echo "==== ZV-E10 II open gate 57k putback dsq menu, kit $VERSION: zve10m2_apply.py putback57 --dsq-menu (395c5ed65b47); U38 9d2f9924 S17 45c76d58 K20 0d365c13 K17 a76ddde4 L6 e73b6c4c L14 ddc7e1f9 UC16 6c8ed0a9 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply putback57 --dsq-menu "$@"
rc=$?
echo "(ZV-E10 II open gate 57k putback dsq menu, kit $VERSION, finished)"
exit $rc

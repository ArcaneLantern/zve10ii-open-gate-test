#!/bin/bash
# ZV-E10 II (firmware 1.02): the open gate WITH THE DE-SQUEEZE DISPLAY MENU (kit 0.2): open_gate_apply, then U37: MENU, the page of Brightness Setup, De-Squeeze Display with 3:2, 2:1, 2.25:1, 2.39:1, 2.55:1, 1.33V, 1.5V, 1.6V, 1.7V for movie and stills. A new menu item for this body; built and emulated, not run on a ZV-E10 II.
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate apply dsq menu - kit $VERSION"
echo "==== ZV-E10 II open gate apply dsq menu, kit $VERSION: zve10m2_apply.py apply --dsq-menu (73bd464e558c); check c9b06323 L13 fe15ab1e L5 655a1377 L16 95422e7c L19 4fc317ba S16 36c1791d U37 44467603 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply apply --dsq-menu "$@"
rc=$?
echo "(ZV-E10 II open gate apply dsq menu, kit $VERSION, finished)"
exit $rc

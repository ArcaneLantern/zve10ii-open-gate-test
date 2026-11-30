#!/bin/bash
# ZV-E10 II (firmware 1.02): the 5.76K state with the De-Squeeze Display menu (U37 after S16).
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate 57k apply dsq menu - kit $VERSION"
echo "==== ZV-E10 II open gate 57k apply dsq menu, kit $VERSION: zve10m2_apply.py apply57 --dsq-menu (73bd464e558c); check c9b06323 L13 fe15ab1e L5 655a1377 K16 b553099c K19 6c1ea5ff S16 36c1791d U37 44467603 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply apply57 --dsq-menu "$@"
rc=$?
echo "(ZV-E10 II open gate 57k apply dsq menu, kit $VERSION, finished)"
exit $rc

#!/bin/bash
# ZV-E10 II (firmware 1.02): the open gate with the A6700 contributor's sensor window (W5: 5952x3876 from row 214, 2.4 percent too tall) in the place of the exact 3:2 one. Only if the default apply does not work.
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate apply a6700 window - kit $VERSION"
echo "==== ZV-E10 II open gate apply a6700 window, kit $VERSION: zve10m2_apply.py apply --a6700-window (73bd464e558c); check c9b06323 L13 fe15ab1e W5 cb410bd4 L16 95422e7c L19 4fc317ba S16 36c1791d ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply apply --a6700-window "$@"
rc=$?
echo "(ZV-E10 II open gate apply a6700 window, kit $VERSION, finished)"
exit $rc

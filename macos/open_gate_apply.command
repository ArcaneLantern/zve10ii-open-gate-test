#!/bin/bash
# ZV-E10 II (firmware 1.02): THE OPEN GATE (cold boot, Still mode): the read-only check, then L13, L5, L16, L19, S16, all in ONE USB session. A 3840x2560 file of the exact 3:2 sensor window 5952x3968 (the FX30 kit's window) in XAVC HS 4K and XAVC S 4K at 24p (25p on PAL), MP4 headers at 3840x2560, the rear screen at 3:2 (sent only if the check reads rear panel type 3).
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate apply - kit $VERSION"
echo "==== ZV-E10 II open gate apply, kit $VERSION: zve10m2_apply.py apply (73bd464e558c); check c9b06323 L13 fe15ab1e L5 655a1377 L16 95422e7c L19 4fc317ba S16 36c1791d ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply apply "$@"
rc=$?
echo "(ZV-E10 II open gate apply, kit $VERSION, finished)"
exit $rc

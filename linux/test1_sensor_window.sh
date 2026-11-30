#!/bin/bash
# ZV-E10 II (firmware 1.02): DIAGNOSTIC 1, NOT A STATE TO SHOOT WITH (for open gate itself run open_gate_apply): raw write buffer and sensor side only (L13 + L5), then one read-only session in Movie. Expected: a steady picture and 3840x2160 clips holding the 3:2 window squeezed.
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate test1 sensor window - kit $VERSION"
echo "==== ZV-E10 II open gate test1 sensor window, kit $VERSION: zve10m2_apply.py test1 --movie-check (73bd464e558c); check c9b06323 L13 fe15ab1e L5 655a1377 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply test1 --movie-check "$@"
rc=$?
echo "(ZV-E10 II open gate test1 sensor window, kit $VERSION, finished)"
exit $rc

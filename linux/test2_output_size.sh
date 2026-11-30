#!/bin/bash
# ZV-E10 II (firmware 1.02): DIAGNOSTIC 2, NOT A STATE TO SHOOT WITH AND NOT MEANT TO RECORD: diagnostic 1 plus the output size 3840x2560 (L13 + L5 + L16), WITHOUT the encoder step, then one read-only session. Expected, and the correct result: a steady picture, and a recording that STOPS BY ITSELF AFTER ABOUT A SECOND (the encoder is still set for 2,160 rows).
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate test2 output size - kit $VERSION"
echo "==== ZV-E10 II open gate test2 output size, kit $VERSION: zve10m2_apply.py test2 --movie-check (73bd464e558c); check c9b06323 L13 fe15ab1e L5 655a1377 L16 95422e7c ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply test2 --movie-check "$@"
rc=$?
echo "(ZV-E10 II open gate test2 output size, kit $VERSION, finished)"
exit $rc

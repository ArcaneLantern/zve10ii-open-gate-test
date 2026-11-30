#!/bin/bash
# ZV-E10 II (firmware 1.02): only the screen step S16 (the 3:2 rear screen filled, the focus frames moved), on top of an applied open gate. Sent only if the read-only check reads rear panel type 3.
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate screen apply - kit $VERSION"
echo "==== ZV-E10 II open gate screen apply, kit $VERSION: zve10m2_apply.py screen (73bd464e558c); check c9b06323 S16 36c1791d ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply screen "$@"
rc=$?
echo "(ZV-E10 II open gate screen apply, kit $VERSION, finished)"
exit $rc

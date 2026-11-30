#!/bin/bash
# ZV-E10 II (firmware 1.02): the open gate with the MP4 headers left at 3840x2160 (N19 for L19).
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate apply no meta - kit $VERSION"
echo "==== ZV-E10 II open gate apply no meta, kit $VERSION: zve10m2_apply.py apply --no-meta (73bd464e558c); check c9b06323 L13 fe15ab1e L5 655a1377 L16 95422e7c N19 a338b9cb S16 36c1791d ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply apply --no-meta "$@"
rc=$?
echo "(ZV-E10 II open gate apply no meta, kit $VERSION, finished)"
exit $rc

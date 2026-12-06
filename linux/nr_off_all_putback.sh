#!/bin/bash
# ZV-E10 II (firmware 1.02): put back temporal 3DNR, spatial NR and LIM28 limiter (Z17, V17) in cpapp-b.bin.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II NR Off All put back - kit $VERSION"
echo "==== ZV-E10 II NR Off All put back, kit $VERSION: zve10m2_apply.py nr-putback --nr-off --lim28-off (Z17, V17) ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply nr-putback --nr-off --lim28-off "$@"
rc=$?
echo "(ZV-E10 II NR Off All put back, kit $VERSION, finished)"
exit $rc

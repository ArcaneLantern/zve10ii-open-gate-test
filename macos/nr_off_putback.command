#!/bin/bash
# ZV-E10 II (firmware 1.02): put back temporal 3DNR and spatial NR (Y17, V17) in cpapp-b.bin.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II NR Off put back - kit $VERSION"
echo "==== ZV-E10 II NR Off put back, kit $VERSION: zve10m2_apply.py nr-putback (Y17, V17) ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply nr-putback "$@"
rc=$?
echo "(ZV-E10 II NR Off put back, kit $VERSION, finished)"
exit $rc

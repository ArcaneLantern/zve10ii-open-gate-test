#!/bin/bash
# ZV-E10 II (firmware 1.02): disable temporal 3DNR (V16) and spatial NR (Y16) in cpapp-b.bin (< 0xbc4000).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. WRITES TEMPORARY bytes into coprocessor memory. A cold boot (battery out for 10 seconds) returns it to stock.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II NR Off (temporal + spatial) - kit $VERSION"
echo "==== ZV-E10 II NR Off, kit $VERSION: zve10m2_apply.py nr-off (V16, Y16) ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply nr-off "$@"
rc=$?
echo "(ZV-E10 II NR Off, kit $VERSION, finished)"
exit $rc

#!/bin/bash
# ZV-E10 II (firmware 1.02): put back Focus Magnifier during Bright Monitoring (G38, brightmag_zve10m2_v1).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. Restores stock exclusion at 0x3290a8c in appFw.so.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II Bright Monitoring Focus Magnifier putback - kit $VERSION"
echo "==== ZV-E10 II Bright Monitoring Focus Magnifier putback, kit $VERSION: zve10m2_apply.py brightmag-putback; G38 4d1b9eb5 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply brightmag-putback "$@"
rc=$?
echo "(ZV-E10 II Bright Monitoring Focus Magnifier putback, kit $VERSION, finished)"
exit $rc

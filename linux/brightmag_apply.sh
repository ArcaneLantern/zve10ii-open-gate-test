#!/bin/bash
# ZV-E10 II (firmware 1.02): unlock Focus Magnifier during Bright Monitoring (G37, brightmag_zve10m2_v1).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. WRITES into appFw.so in main-processor memory (cold boot restores stock).
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II Bright Monitoring Focus Magnifier - kit $VERSION"
echo "==== ZV-E10 II Bright Monitoring Focus Magnifier, kit $VERSION: zve10m2_apply.py brightmag; G37 a545c98a ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply brightmag "$@"
rc=$?
echo "(ZV-E10 II Bright Monitoring Focus Magnifier, kit $VERSION, finished)"
exit $rc

#!/bin/bash
# ZV-E10 II (firmware 1.02): scoped 3:2 NRT XML sidecar + Long-GOP AVC level (xml3x2_zve10m2_v1: X19 apply).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II xml3x2 apply - kit $VERSION"
echo "==== ZV-E10 II xml3x2 apply, kit $VERSION: zve10m2_apply.py xml3x2; check c9b06323 X19 534a8818 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply xml3x2 "$@"
rc=$?
echo "(ZV-E10 II xml3x2 apply, kit $VERSION, finished)"
exit $rc

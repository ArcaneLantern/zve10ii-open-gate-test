#!/bin/bash
# ZV-E10 II (firmware 1.02): put back dynamic open-gate DDX BASE (0x8000) lookup + ddxcopy shifter fix (ddxcopy_zve10m2_v1 + ddxbase_zve10m2_v1: Z17/Y17/E17/D17).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II ddxbase putback - kit $VERSION"
echo "==== ZV-E10 II ddxbase putback, kit $VERSION: zve10m2_apply.py ddxbase-putback; Z17 7f07b148 Y17 53698c38 E17 238ce9b9 D17 7dda20cf ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply ddxbase-putback "$@"
rc=$?
echo "(ZV-E10 II ddxbase putback, kit $VERSION, finished)"
exit $rc

#!/bin/bash
# ZV-E10 II (firmware 1.02): dynamic open-gate DDX BASE (0x8000) lookup + ddxcopy shifter fix (ddxbase_zve10m2_v1 + ddxcopy_zve10m2_v1: D16/E16/Y16/Z16).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II ddxbase apply - kit $VERSION"
echo "==== ZV-E10 II ddxbase apply, kit $VERSION: zve10m2_apply.py ddxbase; D16 2bbbb6c6 E16 e6356eb2 Y16 0fce6b6a Z16 ebb3d2d5 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply ddxbase "$@"
rc=$?
echo "(ZV-E10 II ddxbase apply, kit $VERSION, finished)"
exit $rc

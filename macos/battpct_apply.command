#!/bin/bash
# ZV-E10 II (firmware 1.02): third-party battery % + caution #0x41b bypass (battpct_zve10m2_v1: j36 check + j37 apply).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. WRITES into the camera's memory (not firmware, not settings).
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II battpct apply - kit $VERSION"
echo "==== ZV-E10 II battpct apply, kit $VERSION: zve10m2_apply.py battpct; j36 dda5f5d4 j37 51b5c84c ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply battpct "$@"
rc=$?
echo "(ZV-E10 II battpct apply, kit $VERSION, finished)"
exit $rc

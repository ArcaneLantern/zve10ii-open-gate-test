#!/bin/bash
# ZV-E10 II (firmware 1.02): put back xml3x2_zve10m2_v1 (X20 putback).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II xml3x2 putback - kit $VERSION"
echo "==== ZV-E10 II xml3x2 putback, kit $VERSION: zve10m2_apply.py xml3x2-putback; X20 e57674f4 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply xml3x2-putback "$@"
rc=$?
echo "(ZV-E10 II xml3x2 putback, kit $VERSION, finished)"
exit $rc

#!/bin/bash
# ZV-E10 II (firmware 1.02): put back third-party battery % + caution #0x41b bypass (battpct_zve10m2_v1: j38 putback).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II battpct putback - kit $VERSION"
echo "==== ZV-E10 II battpct putback, kit $VERSION: zve10m2_apply.py battpct-putback; j38 351ab207 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply battpct-putback "$@"
rc=$?
echo "(ZV-E10 II battpct putback, kit $VERSION, finished)"
exit $rc

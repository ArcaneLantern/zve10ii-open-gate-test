#!/bin/bash
# ZV-E10 II (firmware 1.02): put back tiered V30/V60 card-speed cap <= 400 Mbps (cardspeed400_zve10m2_v1: c38 putback).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II cardspeed400 putback - kit $VERSION"
echo "==== ZV-E10 II cardspeed400 putback, kit $VERSION: zve10m2_apply.py cardspeed400-putback; c38 c3305a15 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply cardspeed400-putback "$@"
rc=$?
echo "(ZV-E10 II cardspeed400 putback, kit $VERSION, finished)"
exit $rc

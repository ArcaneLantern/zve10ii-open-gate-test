#!/bin/bash
# ZV-E10 II (firmware 1.02): tiered V30/V60 card-speed cap <= 400 Mbps (cardspeed400_zve10m2_v1: c36 check + c37 apply).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II cardspeed400 apply - kit $VERSION"
echo "==== ZV-E10 II cardspeed400 apply, kit $VERSION: zve10m2_apply.py cardspeed400; c36 dbac9360 c37 b00f28be ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply cardspeed400 "$@"
rc=$?
echo "(ZV-E10 II cardspeed400 apply, kit $VERSION, finished)"
exit $rc

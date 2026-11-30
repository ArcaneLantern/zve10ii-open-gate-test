#!/bin/bash
# ZV-E10 II (firmware 1.02): put back the state open_gate_apply_a6700_window applied (W6 for L6).
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate putback a6700 window - kit $VERSION"
echo "==== ZV-E10 II open gate putback a6700 window, kit $VERSION: zve10m2_apply.py putback --a6700-window (73bd464e558c); S17 45c76d58 L20 fe8a6b70 L17 3b662320 W6 7d02e3ac L14 ddc7e1f9 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply putback --a6700-window "$@"
rc=$?
echo "(ZV-E10 II open gate putback a6700 window, kit $VERSION, finished)"
exit $rc

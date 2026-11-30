#!/bin/bash
# ZV-E10 II (firmware 1.02): put back only the screen step (S17).
# UNTESTED ON A ZV-E10 II. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; so does a restart of the camera core. Whether the power switch alone does is not known on the ZV-E10 II: keep the camera switched on.
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate screen putback - kit $VERSION"
echo "==== ZV-E10 II open gate screen putback, kit $VERSION: zve10m2_apply.py screen-putback (73bd464e558c); S17 45c76d58 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply screen-putback "$@"
rc=$?
echo "(ZV-E10 II open gate screen putback, kit $VERSION, finished)"
exit $rc

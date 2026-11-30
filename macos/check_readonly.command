#!/bin/bash
# ZV-E10 II (firmware 1.02): read-only check of the open-gate sites and the panel types. Verdict READY / NOT READY.
# READ-ONLY: nothing in the camera's memory or settings is changed. Extra options are passed on, e.g.  --dry-run  --selftest
VERSION="0.2"
printf '\033]0;%s\007' "ZV-E10 II open gate check readonly - kit $VERSION"
echo "==== ZV-E10 II open gate check readonly, kit $VERSION: zve10m2_run.py check; check c9b06323 ===="
cd "$(dirname "$0")" || exit 1
case " $* " in
  *" --dry-run "*|*" --selftest "*) "$PWD/run.sh" run check "$@"; rc=$?; echo "(ZV-E10 II open gate check readonly, kit $VERSION, finished)"; exit $rc ;;
esac
read -r -p "Firmware version shown in the camera's menu (Setup, Version), e.g. 1.02: " FWV
echo "The results go to windows/camera_private (newest folder). Zip that folder and send it back."
"$PWD/run.sh" run check --go --firmware-shown "$FWV" "$@"
rc=$?
echo "(ZV-E10 II open gate check readonly, kit $VERSION, finished)"
exit $rc
